"""ASM-Lite API: local stateful reference implementation with strict scope gate."""
from __future__ import annotations
import os, json, time, hashlib, hmac, secrets, io, csv, re, logging, ipaddress
from datetime import datetime, timedelta, timezone
from typing import Optional, Literal, Any
from urllib.parse import urlparse

import jwt
import httpx
from fastapi import FastAPI, Depends, HTTPException, Request, Response, Header
from fastapi.responses import RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, ForeignKey, Text, JSON, UniqueConstraint, select, desc, inspect, text, event
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from pwdlib import PasswordHash

log = logging.getLogger("asm")
SECRET = os.getenv("ASM_SECRET_KEY", "dev-only-change-this-secret")
if SECRET == "dev-only-change-this-secret": log.warning("Using development JWT secret; configure ASM_SECRET_KEY.")
DB_URL = os.getenv("ASM_DATABASE_URL", "sqlite:///./asm_lite.db")
if DB_URL.startswith("postgresql://"):DB_URL=DB_URL.replace("postgresql://","postgresql+psycopg://",1)
engine = create_engine(DB_URL, connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {}, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
Base = declarative_base()
hasher = PasswordHash.recommended()

ROLES = ("Administrador", "Analista", "Gestor", "Auditor")
PERMISSIONS = {
 "Administrador": {"dashboard","assets","findings_read","findings_write","scan","reports","scope_write","users","audit","automation","alerts"},
 "Analista": {"dashboard","assets","findings_read","findings_write","scan","reports","alerts"},
 "Gestor": {"dashboard","reports"}, "Auditor": {"audit"},
}
PERMISSIONS['Administrador'].update({'ml_read', 'ml_write'})
PERMISSIONS['Analista'].add('ml_read')

class User(Base):
 __tablename__="users"
 id=Column(Integer,primary_key=True); username=Column(String(80),unique=True,nullable=False); full_name=Column(String(160),nullable=False)
 password_hash=Column(String(255),nullable=False); role=Column(String(30),nullable=False); active=Column(Boolean,default=True,nullable=False)
 last_login=Column(DateTime(timezone=True)); created_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class UserProfile(Base):
 __tablename__="user_profiles"
 user_id=Column(Integer,ForeignKey("users.id"),primary_key=True); email=Column(String(254)); phone=Column(String(40)); timezone_name=Column(String(64),default="America/Lima",nullable=False)
class RevokedToken(Base):
 __tablename__="revoked_tokens"
 jti=Column(String(128),primary_key=True); expires_at=Column(DateTime(timezone=True),nullable=False); revoked_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False); user_id=Column(Integer,ForeignKey("users.id"),nullable=False)
class Domain(Base):
 __tablename__="authorized_domains"
 id=Column(Integer,primary_key=True); domain=Column(String(253),unique=True,nullable=False); enabled=Column(Boolean,default=False,nullable=False); authorization_ref=Column(String(160)); owner=Column(String(160)); authorization_expires_at=Column(DateTime(timezone=True)); approved_ports=Column(JSON,default=lambda:[80,443]); ids_coordinated=Column(Boolean,default=False,nullable=False); scan_window=Column(String(120)); source_ip=Column(String(64)); created_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class Scan(Base):
 __tablename__="scan_history"
 id=Column(Integer,primary_key=True); started_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); finished_at=Column(DateTime(timezone=True))
 trigger=Column(String(30),nullable=False); domains_scanned=Column(JSON,default=list); assets_found=Column(Integer,default=0); assets_new=Column(Integer,default=0); assets_removed=Column(Integer,default=0)
 findings_new=Column(Integer,default=0); findings_persistent=Column(Integer,default=0); findings_resolved=Column(Integer,default=0); source_ip=Column(String(60)); status=Column(String(20),default="running"); justification=Column(Text)
class Asset(Base):
 __tablename__="external_assets"
 __table_args__=(UniqueConstraint("fqdn","port",name="uq_asset_fqdn_port"),)
 id=Column(Integer,primary_key=True); root_domain=Column(String(253),nullable=False); fqdn=Column(String(253),nullable=False,index=True); ip_address=Column(String(64)); port=Column(Integer,default=443); protocol=Column(String(12),default="https")
 http_status=Column(Integer); title=Column(String(512)); technologies=Column(JSON,default=list); tls_expires_at=Column(DateTime(timezone=True)); is_inventoried=Column(Boolean,default=False); status=Column(String(20),default="active")
 first_seen=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); last_seen=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); last_change=Column(String(20),default="persistent")
class Finding(Base):
 __tablename__="findings"
 id=Column(Integer,primary_key=True); asset_id=Column(Integer,ForeignKey("external_assets.id"),nullable=False); scan_id=Column(Integer,ForeignKey("scan_history.id")); fingerprint=Column(String(64),nullable=False,index=True)
 category=Column(String(60),nullable=False); severity=Column(String(20),nullable=False); base_severity=Column(String(20),nullable=False); evidence=Column(JSON,default=dict); llm_explanation=Column(Text,default="Evaluación basada exclusivamente en evidencia determinista."); recommendation=Column(Text,default="Validar el servicio y aplicar la configuración segura recomendada por el fabricante.")
 llm_confidence=Column(Integer,default=100); severity_adjustment=Column(Integer,default=0); adjustment_reason=Column(Text); diff_state=Column(String(20),default="new"); status=Column(String(24),default="abierto"); reviewed_by=Column(String(80)); reviewed_at=Column(DateTime(timezone=True)); created_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); updated_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class FindingComment(Base):
 __tablename__="finding_comments"
 id=Column(Integer,primary_key=True); finding_id=Column(Integer,ForeignKey("findings.id"),nullable=False,index=True); user_id=Column(Integer,ForeignKey("users.id"),nullable=False); username=Column(String(80),nullable=False); comment=Column(Text,nullable=False); created_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False)
class FindingAssignment(Base):
 __tablename__="finding_assignments"
 finding_id=Column(Integer,ForeignKey("findings.id"),primary_key=True); user_id=Column(Integer,ForeignKey("users.id"),nullable=False); assigned_by=Column(Integer,ForeignKey("users.id"),nullable=False); assigned_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False)
class FindingHistory(Base):
 __tablename__="finding_history"
 id=Column(Integer,primary_key=True); finding_id=Column(Integer,ForeignKey("findings.id"),nullable=False,index=True); user_id=Column(Integer,ForeignKey("users.id")); username=Column(String(80),nullable=False); event=Column(String(40),nullable=False); old_value=Column(String(160)); new_value=Column(String(160)); justification=Column(Text); created_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False)
class ScanAssetSnapshot(Base):
 __tablename__="scan_asset_snapshots"
 __table_args__=(UniqueConstraint("scan_id","fqdn","port",name="uq_scan_asset_snapshot"),)
 id=Column(Integer,primary_key=True); scan_id=Column(Integer,ForeignKey("scan_history.id"),nullable=False,index=True); asset_id=Column(Integer,ForeignKey("external_assets.id")); root_domain=Column(String(253),nullable=False); fqdn=Column(String(253),nullable=False); port=Column(Integer,nullable=False); protocol=Column(String(12),nullable=False); signature=Column(String(64),nullable=False); observed=Column(Boolean,default=True,nullable=False); payload=Column(JSON,default=dict); created_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False)
class ScanFindingSnapshot(Base):
 __tablename__="scan_finding_snapshots"
 __table_args__=(UniqueConstraint("scan_id","fingerprint",name="uq_scan_finding_snapshot"),)
 id=Column(Integer,primary_key=True); scan_id=Column(Integer,ForeignKey("scan_history.id"),nullable=False,index=True); finding_id=Column(Integer,ForeignKey("findings.id")); fingerprint=Column(String(64),nullable=False); category=Column(String(60),nullable=False); severity=Column(String(20),nullable=False); payload=Column(JSON,default=dict); created_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False)
class Audit(Base):
 __tablename__="audit_log"
 id=Column(Integer,primary_key=True); ts=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False); user_id=Column(Integer); username=Column(String(80)); role=Column(String(30)); action=Column(String(120),nullable=False); module=Column(String(80),nullable=False); ip=Column(String(64)); details=Column(JSON,default=dict)
class Setting(Base):
 __tablename__="system_settings"
 key=Column(String(100),primary_key=True); value=Column(JSON,nullable=False)
class Notification(Base):
 __tablename__="notifications"
 id=Column(Integer,primary_key=True); scan_id=Column(Integer,ForeignKey("scan_history.id")); finding_id=Column(Integer,ForeignKey("findings.id")); channel=Column(String(30),nullable=False,default="outbox"); status=Column(String(30),nullable=False,default="queued"); payload=Column(JSON,default=dict); created_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False); acknowledged_at=Column(DateTime(timezone=True)); acknowledged_by=Column(String(80))
class Ticket(Base):
 __tablename__="tickets"
 id=Column(Integer,primary_key=True); finding_id=Column(Integer,ForeignKey("findings.id"),nullable=False); provider=Column(String(40),nullable=False,default="manual"); external_id=Column(String(160)); status=Column(String(30),nullable=False,default="pending"); url=Column(String(512)); created_at=Column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),nullable=False)

class LoginIn(BaseModel): username:str; password:str
class UserCreate(BaseModel): username:str=Field(min_length=3,max_length=80); full_name:str; password:str=Field(min_length=12); role:Literal["Administrador","Analista","Gestor","Auditor"]
class UserUpdate(BaseModel):
 full_name:Optional[str]=Field(default=None,min_length=1,max_length=160)
 role:Optional[Literal["Administrador","Analista","Gestor","Auditor"]]=None
 active:Optional[bool]=None
class ProfileUpdate(BaseModel):
 email:Optional[str]=Field(default=None,max_length=254)
 phone:Optional[str]=Field(default=None,max_length=40)
 timezone:Optional[str]=Field(default=None,min_length=1,max_length=64)
class PasswordChange(BaseModel):
 current_password:str
 new_password:str=Field(min_length=12,max_length=256)
class DomainIn(BaseModel):
 domain:str
 authorization_ref:str=Field(min_length=4,max_length=160)
 owner:str=Field(min_length=2,max_length=160)
 enabled:bool=False
 authorization_expires_at:Optional[datetime]=None
 approved_ports:list[int]=Field(default_factory=lambda:[80,443],min_length=1,max_length=8)
 ids_coordinated:bool=False
 scan_window:Optional[str]=Field(default=None,max_length=120)
 source_ip:Optional[str]=Field(default=None,max_length=64)
class ScanIn(BaseModel):
 justification:str=Field(min_length=12,max_length=1000)
 confirmation:str=Field(pattern=r"^AUTORIZO-SCAN$")
 domain:Optional[str]=Field(default=None,max_length=253)
class FindingUpdate(BaseModel):
 status:Optional[Literal["nuevo","abierto","en_remediacion","resuelto","falso_positivo","aceptado"]]=None
 comment:Optional[str]=Field(default=None,max_length=2000)
 assignee_id:Optional[int]=Field(default=None,gt=0)
class FindingCommentIn(BaseModel): comment:str=Field(min_length=1,max_length=2000)
class AutomationSettingsIn(BaseModel):
 enabled:bool=False
 channels:list[Literal["outbox","slack","telegram"]]=Field(default_factory=lambda:["outbox"])
 create_tickets:bool=False
 ticket_provider:Literal["manual","osTicket","Redmine"]="manual"
class NotificationAcknowledge(BaseModel): note:Optional[str]=Field(default=None,max_length=1000)
class TicketCreate(BaseModel):
 finding_id:int=Field(gt=0)
 provider:Literal["manual","osTicket","Redmine"]="manual"
 external_id:Optional[str]=Field(default=None,max_length=160)
 url:Optional[str]=Field(default=None,max_length=512)
class AutomationLogIn(BaseModel):
 action:str=Field(min_length=3,max_length=120)
 execution_id:Optional[str]=Field(default=None,max_length=160)
 status:Literal["started","completed","failed"]="completed"
 details:dict[str,Any]=Field(default_factory=dict)
class ObservationAsset(BaseModel):
 fqdn:str=Field(min_length=4,max_length=253)
 port:int=Field(default=443,ge=1,le=65535)
 protocol:Literal["http","https"]="https"
 ip_address:Optional[str]=None
 http_status:Optional[int]=Field(default=None,ge=100,le=599)
 title:Optional[str]=Field(default=None,max_length=512)
 technologies:list[str]=Field(default_factory=list,max_length=50)
 tls_expires_at:Optional[datetime]=None
 is_inventoried:bool=False
class ObservationFinding(BaseModel):
 fqdn:str=Field(min_length=4,max_length=253)
 port:int=Field(default=443,ge=1,le=65535)
 category:str=Field(min_length=3,max_length=60)
 severity:Literal["Crítica","Alta","Media","Baja"]
 evidence:dict[str,Any]=Field(default_factory=dict)
 explanation:str=Field(default="Evaluación basada exclusivamente en evidencia determinista.",min_length=12,max_length=1200)
 recommendation:str=Field(default="Validar el servicio y aplicar una configuración segura.",min_length=8,max_length=1200)
 confidence:float=Field(default=1,ge=0,le=1)
 base_severity:Optional[Literal["Crítica","Alta","Media","Baja"]]=None
 severity_adjustment:int=Field(default=0,ge=-1,le=1)
class ObservationRunIn(BaseModel):
 domains:list[str]=Field(min_length=1,max_length=50)
 assets:list[ObservationAsset]=Field(default_factory=list,max_length=10000)
 findings:list[ObservationFinding]=Field(default_factory=list,max_length=10000)
 source_label:str=Field(default="laboratorio autorizado",min_length=3,max_length=160)
 complete:bool=True

security=HTTPBearer(auto_error=False)
app=FastAPI(title="ASM-Lite API",version="1.0.0",description="Monitoreo autorizado ASM-lite; escaneo real deshabilitado por defecto.")
origins=os.getenv("ASM_CORS_ORIGINS","http://127.0.0.1:5173,http://localhost:5173").split(",")
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_credentials=True,allow_methods=["GET","POST","PATCH","PUT","OPTIONS"],allow_headers=["Authorization","Content-Type"])

@app.on_event("startup")
def startup():
 Base.metadata.create_all(engine)
 if DB_URL.startswith("sqlite"):
  expected={"authorization_expires_at":"DATETIME","approved_ports":"JSON","ids_coordinated":"BOOLEAN NOT NULL DEFAULT 0","scan_window":"VARCHAR(120)","source_ip":"VARCHAR(64)"}
  existing={item["name"] for item in inspect(engine).get_columns("authorized_domains")}
  with engine.begin() as connection:
   for name,sql_type in expected.items():
    if name not in existing: connection.execute(text(f"ALTER TABLE authorized_domains ADD COLUMN {name} {sql_type}"))
  finding_existing={item["name"] for item in inspect(engine).get_columns("findings")}
  with engine.begin() as connection:
   if "severity_adjustment" not in finding_existing: connection.execute(text("ALTER TABLE findings ADD COLUMN severity_adjustment INTEGER DEFAULT 0"))
   if "adjustment_reason" not in finding_existing: connection.execute(text("ALTER TABLE findings ADD COLUMN adjustment_reason TEXT"))
 with SessionLocal() as db:
  if not db.scalar(select(User).where(User.username=="admin")):
   pwd=os.getenv("ASM_ADMIN_PASSWORD","ChangeMe!2026")
   db.add(User(username="admin",full_name="ASM Administrator",password_hash=hasher.hash(pwd),role="Administrador")); db.commit()
 from app.audit_integrity import install_audit_guards
 install_audit_guards(engine)

@app.middleware("http")
async def audit_requests(request:Request, call_next):
 start=time.monotonic(); response=None
 try:
  response=await call_next(request); return response
 finally:
  path=request.url.path
  if not path.startswith("/health") and path not in ("/openapi.json","/docs","/redoc"):
   try:
    payload=getattr(request.state,"principal",{}) or {}
    with SessionLocal() as db:
     db.add(Audit(username=payload.get("username"),user_id=payload.get("uid"),role=payload.get("role"),action=f"{request.method} {path}",module=path.split("/")[2] if len(path.split("/"))>2 else "system",ip=request.client.host if request.client else None,details={"status":response.status_code if response else 500,"duration_ms":int((time.monotonic()-start)*1000)})); db.commit()
   except Exception: log.exception("Audit append failed")

def session_dep():
 with SessionLocal() as db: yield db

def issue_token(u:User):
 now=datetime.now(timezone.utc); expires=now+timedelta(minutes=30)
 token=jwt.encode({"sub":str(u.id),"iat":now,"exp":expires,"jti":secrets.token_urlsafe(24)},SECRET,algorithm="HS256")
 return token, expires

def principal(request:Request, creds:HTTPAuthorizationCredentials=Depends(security), db:Session=Depends(session_dep)):
 if not creds: raise HTTPException(401,"Autenticación requerida")
 try: data=jwt.decode(creds.credentials,SECRET,algorithms=["HS256"])
 except jwt.PyJWTError: raise HTTPException(401,"Token inválido o expirado")
 jti=data.get("jti")
 if jti and db.get(RevokedToken,jti): raise HTTPException(401,"Sesión cerrada")
 u=db.get(User,int(data.get("sub",0)))
 if not u or not u.active: raise HTTPException(401,"Cuenta desactivada")
 if engine.dialect.name=='postgresql':
  for key,value in {'app.user_id':str(u.id),'app.username':u.username,'app.role':u.role,'app.ip':request.client.host if request.client else ''}.items():
   db.execute(text('SELECT set_config(:key,:value,true)'),{'key':key,'value':value})
 result={"uid":u.id,"username":u.username,"role":u.role,"jti":jti,"exp":data.get("exp")}; request.state.principal=result; return result

def require(permission:str):
 def dep(p=Depends(principal)):
  if permission not in PERMISSIONS.get(p["role"],set()): raise HTTPException(403,"Permiso insuficiente")
  return p
 return dep

def audit(db:Session,p:dict,action:str,module:str,request:Request,details:dict|None=None):
 db.add(Audit(user_id=p["uid"],username=p["username"],role=p["role"],action=action,module=module,ip=request.client.host if request.client else None,details=details or {}))

AUTOMATION_SETTINGS_KEY="automation_alerts"
DEFAULT_AUTOMATION_SETTINGS={"enabled":False,"channels":["outbox"],"create_tickets":False,"ticket_provider":"manual"}
def automation_settings(db:Session):
 setting=db.get(Setting,AUTOMATION_SETTINGS_KEY)
 return {**DEFAULT_AUTOMATION_SETTINGS,**(setting.value if setting else {})}

def serialize_user(u:User, profile:UserProfile|None=None):
 return {"id":u.id,"username":u.username,"full_name":u.full_name,"role":u.role,"active":u.active,"last_login":u.last_login.isoformat() if u.last_login else None,"profile":{"email":profile.email,"phone":profile.phone,"timezone":profile.timezone_name} if profile else {"email":None,"phone":None,"timezone":"America/Lima"}}

def serialize_asset(a):
 return {"id":a.id,"root_domain":a.root_domain,"fqdn":a.fqdn,"ip_address":a.ip_address,"port":a.port,"protocol":a.protocol,"http_status":a.http_status,"title":a.title,"technologies":a.technologies or [],"tls_expires_at":a.tls_expires_at.isoformat() if a.tls_expires_at else None,"is_inventoried":a.is_inventoried,"status":a.status,"last_seen":a.last_seen.isoformat() if a.last_seen else None,"diff_state":a.last_change}
def serialize_finding(f,assignment:FindingAssignment|None=None,comment_count:int=0):
 return {"id":f.id,"asset_id":f.asset_id,"category":f.category,"severity":f.severity,"base_severity":f.base_severity,"evidence":f.evidence,"explanation":f.llm_explanation,"recommendation":f.recommendation,"confidence":f.llm_confidence/100,"diff_state":f.diff_state,"status":f.status,"reviewed_by":f.reviewed_by,"reviewed_at":f.reviewed_at.isoformat() if f.reviewed_at else None,"assignee_id":assignment.user_id if assignment else None,"comments_count":comment_count,"created_at":f.created_at.isoformat()}

def asset_signature(a):
 return json.dumps({"protocol":a.protocol,"http_status":a.http_status,"title":a.title,"technologies":sorted(a.technologies or []),"tls_expires_at":a.tls_expires_at.isoformat() if a.tls_expires_at else None},sort_keys=True,ensure_ascii=False)
def root_for_fqdn(fqdn:str,roots:set[str]):
 matches=[root for root in roots if fqdn==root or fqdn.endswith("."+root)]
 if not matches: raise HTTPException(422,"El activo no pertenece a un dominio autorizado de la ejecución")
 return max(matches,key=len)
def fingerprint_for(asset_id:int,category:str,evidence:dict):
 canonical=json.dumps(evidence,sort_keys=True,ensure_ascii=False,separators=(",",":"),default=str)
 return hashlib.sha256(f"{asset_id}|{category.strip().lower()}|{canonical}".encode()).hexdigest()

@app.get("/health")
def health(): return {"status":"ok","scanner":"enabled" if os.getenv("ASM_SCAN_ENABLED","false").lower()=="true" else "disabled","timestamp":datetime.now(timezone.utc).isoformat()}
@app.get("/",include_in_schema=False)
def root(): return RedirectResponse(os.getenv('ASM_UI_URL','http://127.0.0.1:8502'))

@app.get("/api/public/dashboard")
def public_dashboard(db:Session=Depends(session_dep)):
 # Read-only aggregate endpoint for pre-auth dashboard access; exposes no identifiers or evidence.
 assets=db.scalars(select(Asset).where(Asset.status=="active")).all(); findings=db.scalars(select(Finding)).all(); scans=db.scalars(select(Scan).order_by(desc(Scan.started_at)).limit(12)).all(); domains=db.scalars(select(Domain).where(Domain.enabled==True)).all()
 sev={x:sum(1 for f in findings if f.severity==x and f.status not in ("resuelto","falso_positivo")) for x in ("Crítica","Alta","Media","Baja")}
 return {"authorized_domains":len(domains),"discovered_subdomains":len({a.fqdn for a in assets}),"assets_total":len(assets),"assets_new":sum(a.last_change=="new" for a in assets),"assets_changed":sum(a.last_change=="changed" for a in assets),"assets_removed":sum(a.status=="removed" for a in db.scalars(select(Asset)).all()),"severity":sev,"findings_open":sum(f.status in ("nuevo","abierto") for f in findings),"findings_remediation":sum(f.status=="en_remediacion" for f in findings),"findings_resolved":sum(f.status=="resuelto" for f in findings),"categories":{},"last_scan":scans[0].started_at.isoformat() if scans else None,"trend":[{"week":s.started_at.strftime("%d %b"),"findings":s.findings_new+s.findings_persistent,"assets":s.assets_found} for s in reversed(scans)],"scanner_enabled":False}
@app.post("/api/auth/login")
def login(body:LoginIn,request:Request,db:Session=Depends(session_dep)):
 u=db.scalar(select(User).where(User.username==body.username))
 if not u or not u.active or not hasher.verify(body.password,u.password_hash): raise HTTPException(401,"Usuario o contraseña incorrectos")
 u.last_login=datetime.now(timezone.utc); db.commit(); token,expires=issue_token(u)
 db.add(Audit(user_id=u.id,username=u.username,role=u.role,action="login",module="auth",ip=request.client.host if request.client else None,details={})); db.commit()
 return {"access_token":token,"token_type":"bearer","expires_in":int((expires-datetime.now(timezone.utc)).total_seconds()),"user":{"id":u.id,"username":u.username,"name":u.full_name,"role":u.role}}
@app.get("/api/auth/me")
def me(p=Depends(principal),db:Session=Depends(session_dep)):
 u=db.get(User,p["uid"]); return serialize_user(u,db.get(UserProfile,u.id))
@app.post("/api/auth/change-password")
def change_password(body:PasswordChange,request:Request,p=Depends(principal),db:Session=Depends(session_dep)):
 u=db.get(User,p["uid"])
 if not hasher.verify(body.current_password,u.password_hash): raise HTTPException(400,"Contraseña actual incorrecta")
 u.password_hash=hasher.hash(body.new_password); audit(db,p,"password_change","auth",request); db.commit(); return {"ok":True}
@app.post("/api/auth/refresh")
def refresh_session(request:Request,p=Depends(principal),db:Session=Depends(session_dep)):
 if p.get("jti"):
  exp=datetime.fromtimestamp(p["exp"],timezone.utc); db.merge(RevokedToken(jti=p["jti"],expires_at=exp,user_id=p["uid"]))
 u=db.get(User,p["uid"]); token,expires=issue_token(u); audit(db,p,"token_refresh","auth",request); db.commit()
 return {"access_token":token,"token_type":"bearer","expires_in":int((expires-datetime.now(timezone.utc)).total_seconds())}
@app.post("/api/auth/logout")
def logout(request:Request,p=Depends(principal),db:Session=Depends(session_dep)):
 if p.get("jti"):
  db.merge(RevokedToken(jti=p["jti"],expires_at=datetime.fromtimestamp(p["exp"],timezone.utc),user_id=p["uid"]))
 audit(db,p,"logout","auth",request); db.commit(); return {"ok":True}
@app.patch("/api/auth/profile")
def update_profile(body:ProfileUpdate,request:Request,p=Depends(principal),db:Session=Depends(session_dep)):
 profile=db.get(UserProfile,p["uid"]) or UserProfile(user_id=p["uid"])
 if body.email is not None: profile.email=body.email or None
 if body.phone is not None: profile.phone=body.phone or None
 if body.timezone is not None: profile.timezone_name=body.timezone
 db.add(profile); audit(db,p,"profile_update","auth",request); db.commit(); return serialize_user(db.get(User,p["uid"]),profile)

@app.get("/api/asm/dashboard")
def dashboard(p=Depends(require("dashboard")),db:Session=Depends(session_dep)):
 assets=db.scalars(select(Asset).where(Asset.status=="active")).all(); findings=db.scalars(select(Finding)).all(); scans=db.scalars(select(Scan).order_by(desc(Scan.started_at)).limit(12)).all(); domains=db.scalars(select(Domain).where(Domain.enabled==True)).all()
 sev={x:sum(1 for f in findings if f.severity==x and f.status not in ("resuelto","falso_positivo")) for x in ("Crítica","Alta","Media","Baja")}
 cats={"Certificados vencidos/próximos":0,"Tecnología obsoleta":0,"Servicios inesperados":0,"Paneles expuestos":0}
 for f in findings:
  c=f.category
  if "certificado" in c: cats["Certificados vencidos/próximos"]+=1
  if "tecnología" in c: cats["Tecnología obsoleta"]+=1
  if "servicio" in c: cats["Servicios inesperados"]+=1
  if "login" in c or "panel" in c: cats["Paneles expuestos"]+=1
 now=datetime.now(timezone.utc); expiring=sum(1 for a in assets if a.tls_expires_at and 0 <= ((a.tls_expires_at if a.tls_expires_at.tzinfo else a.tls_expires_at.replace(tzinfo=timezone.utc))-now).days < 30)
 surface=[{"domain":domain,"assets":sum(a.root_domain==domain for a in assets),"new":sum(a.root_domain==domain and a.last_change=="new" for a in assets),"changed":sum(a.root_domain==domain and a.last_change=="changed" for a in assets)} for domain in sorted({a.root_domain for a in assets})]
 return {"authorized_domains":len(domains),"discovered_subdomains":len({a.fqdn for a in assets}),"assets_total":len(assets),"assets_new":sum(a.last_change=="new" for a in assets),"assets_changed":sum(a.last_change=="changed" for a in assets),"assets_removed":sum(a.status=="removed" for a in db.scalars(select(Asset)).all()),"certificates_expiring":expiring,"severity":sev,"findings_open":sum(f.status in ("nuevo","abierto") for f in findings),"findings_remediation":sum(f.status=="en_remediacion" for f in findings),"findings_resolved":sum(f.status=="resuelto" for f in findings),"review_queue":sum(f.llm_confidence < round(float(os.getenv("ASM_REVIEW_CONFIDENCE_THRESHOLD","0.85"))*100) and f.status not in ("resuelto","falso_positivo","aceptado") for f in findings),"categories":cats,"surface_by_domain":surface,"last_scan":scans[0].started_at.isoformat() if scans else None,"trend":[{"week":s.started_at.strftime("%d %b"),"findings":s.findings_new+s.findings_persistent,"assets":s.assets_found,"new":s.findings_new,"resolved":s.findings_resolved} for s in reversed(scans)],"scanner_enabled":os.getenv("ASM_SCAN_ENABLED","false").lower()=="true","measurement":{"source":"PostgreSQL/SQLite mediante SQLAlchemy","updated_at":now.isoformat(),"scope":"dominios habilitados y observaciones persistidas","limitations":"Los datos importados de laboratorio no equivalen a descubrimiento autónomo."}}
@app.get("/api/asm/assets")
def assets(domain:Optional[str]=None,state:Optional[str]=None,technology:Optional[str]=None,p=Depends(require("assets")),db:Session=Depends(session_dep)):
 q=select(Asset)
 if domain:q=q.where(Asset.root_domain==domain)
 if state:q=q.where(Asset.last_change==state)
 rows=db.scalars(q.order_by(Asset.fqdn)).all()
 if technology: rows=[a for a in rows if any(technology.lower() in str(t).lower() for t in (a.technologies or []))]
 return [serialize_asset(a) for a in rows]
@app.get("/api/asm/assets/{asset_id}")
def asset_detail(asset_id:int,p=Depends(require("assets")),db:Session=Depends(session_dep)):
 a=db.get(Asset,asset_id)
 if not a:raise HTTPException(404,"Activo no encontrado")
 return {**serialize_asset(a),"findings":[serialize_finding(f) for f in db.scalars(select(Finding).where(Finding.asset_id==a.id)).all()]}
@app.get("/api/asm/findings")
def findings(severity:Optional[str]=None,category:Optional[str]=None,status:Optional[str]=None,diff_state:Optional[str]=None,assignee_id:Optional[int]=None,review_only:bool=False,max_confidence:float=0.85,p=Depends(require("findings_read")),db:Session=Depends(session_dep)):
 q=select(Finding).order_by(desc(Finding.created_at))
 for col,val in ((Finding.severity,severity),(Finding.category,category),(Finding.status,status),(Finding.diff_state,diff_state)):
  if val:q=q.where(col==val)
 if review_only:q=q.where(Finding.llm_confidence < round(max(0,min(1,max_confidence))*100),Finding.status.not_in(("resuelto","falso_positivo","aceptado")))
 rows=db.scalars(q).all(); assignments={a.finding_id:a for a in db.scalars(select(FindingAssignment).where(FindingAssignment.finding_id.in_([f.id for f in rows]))).all()} if rows else {}
 if assignee_id is not None: rows=[f for f in rows if assignments.get(f.id) and assignments[f.id].user_id==assignee_id]
 comments={f.id:0 for f in rows}
 for comment in db.scalars(select(FindingComment).where(FindingComment.finding_id.in_(comments.keys()))).all() if comments else []: comments[comment.finding_id]+=1
 return [serialize_finding(f,assignments.get(f.id),comments[f.id]) for f in rows]
@app.get("/api/asm/findings/{finding_id:int}")
def finding_detail(finding_id:int,p=Depends(require("findings_read")),db:Session=Depends(session_dep)):
 f=db.get(Finding,finding_id)
 if not f: raise HTTPException(404,"Hallazgo no encontrado")
 history=db.scalars(select(FindingHistory).where(FindingHistory.finding_id==finding_id).order_by(FindingHistory.created_at)).all()
 return {**serialize_finding(f,db.get(FindingAssignment,f.id)),"history":[{"event":h.event,"old":h.old_value,"new":h.new_value,"justification":h.justification,"username":h.username,"created_at":h.created_at.isoformat()} for h in history]}
@app.get("/api/asm/review-queue")
def review_queue(max_confidence:float=0.85,p=Depends(require("findings_write")),db:Session=Depends(session_dep)):
 return findings(review_only=True,max_confidence=max_confidence,p=p,db=db)
@app.patch("/api/asm/findings/{finding_id}")
def update_finding(finding_id:int,body:FindingUpdate,request:Request,p=Depends(require("findings_write")),db:Session=Depends(session_dep)):
 f=db.get(Finding,finding_id)
 if not f:raise HTTPException(404,"Hallazgo no encontrado")
 changes={}; now=datetime.now(timezone.utc)
 if body.status is not None and body.status!=f.status:
  previous=f.status; changes["status"]=[previous,body.status]; f.status=body.status; f.reviewed_by=p["username"]; f.reviewed_at=now
  db.add(FindingHistory(finding_id=f.id,user_id=p["uid"],username=p["username"],event="status_change",old_value=previous,new_value=body.status,justification=body.comment,created_at=now))
 assignment=db.get(FindingAssignment,f.id)
 if body.assignee_id is not None:
  assignee=db.get(User,body.assignee_id)
  if not assignee or not assignee.active: raise HTTPException(422,"Responsable no encontrado o desactivado")
  old_assignee=assignment.user_id if assignment else None
  if old_assignee!=assignee.id:
   db.merge(FindingAssignment(finding_id=f.id,user_id=assignee.id,assigned_by=p["uid"],assigned_at=now)); changes["assignee_id"]=[old_assignee,assignee.id]
   db.add(FindingHistory(finding_id=f.id,user_id=p["uid"],username=p["username"],event="assignment",old_value=str(old_assignee) if old_assignee else None,new_value=str(assignee.id),created_at=now))
 if body.comment: db.add(FindingComment(finding_id=f.id,user_id=p["uid"],username=p["username"],comment=body.comment,created_at=now)); changes["comment_added"]=True
 if not changes: return serialize_finding(f,assignment)
 f.updated_at=now; audit(db,p,"finding_update","asm",request,{"finding_id":f.id,"changes":changes}); db.commit(); return serialize_finding(f,db.get(FindingAssignment,f.id))
@app.get("/api/asm/findings/{finding_id}/comments")
def finding_comments(finding_id:int,p=Depends(require("findings_read")),db:Session=Depends(session_dep)):
 if not db.get(Finding,finding_id): raise HTTPException(404,"Hallazgo no encontrado")
 return [{"id":c.id,"user_id":c.user_id,"username":c.username,"comment":c.comment,"created_at":c.created_at.isoformat()} for c in db.scalars(select(FindingComment).where(FindingComment.finding_id==finding_id).order_by(FindingComment.created_at)).all()]
@app.post("/api/asm/findings/{finding_id}/comments")
def add_finding_comment(finding_id:int,body:FindingCommentIn,request:Request,p=Depends(require("findings_write")),db:Session=Depends(session_dep)):
 if not db.get(Finding,finding_id): raise HTTPException(404,"Hallazgo no encontrado")
 comment=FindingComment(finding_id=finding_id,user_id=p["uid"],username=p["username"],comment=body.comment); db.add(comment); audit(db,p,"finding_comment_add","asm",request,{"finding_id":finding_id}); db.commit(); return {"id":comment.id,"created_at":comment.created_at.isoformat()}
@app.post("/api/asm/findings/{finding_id}/evaluate")
def evaluate_finding(finding_id:int,request:Request,p=Depends(require("findings_write")),db:Session=Depends(session_dep)):
 f=db.get(Finding,finding_id)
 if not f: raise HTTPException(404,"Hallazgo no encontrado")
 category_map={"certificado_debil":"certificado_debil","certificado_expirado":"certificado_expirado","certificado_autofirmado":"certificado_debil","cifrado_obsoleto_rc4":"certificado_debil","tecnologia_obsoleta":"tecnologia_obsoleta","libreria_vulnerable":"tecnologia_obsoleta","login_expuesto":"login_expuesto","servicio_expuesto":"servicio_expuesto","cors_inseguro":"servicio_expuesto","xss_reflejado":"servicio_expuesto","contenido_mixto":"servicio_expuesto","hsts_inseguro":"certificado_debil","subdominio_olvidado":"subdominio_olvidado"}
 category=category_map.get(f.category.strip().lower())
 if not category: raise HTTPException(422,"La categoría del hallazgo no es compatible con el evaluador IA")
 asset=db.get(Asset,f.asset_id)
 payload={"fqdn":asset.fqdn,"category":category,"base_severity":f.base_severity,"evidence":f.evidence or {}}
 try:
  response=httpx.post(os.getenv("ASM_LLM_URL","http://127.0.0.1:8002").rstrip("/")+"/asm/evaluate",json=payload,timeout=90)
  response.raise_for_status(); result=response.json()
 except httpx.HTTPError as exc:
  f.llm_confidence=0; f.updated_at=datetime.now(timezone.utc)
  audit(db,p,'finding_ai_unavailable','asm',request,{'finding_id':f.id,'requires_review':True}); db.commit()
  raise HTTPException(503,"El evaluador local no está disponible; el hallazgo permanece en revisión humana.") from exc
 cited=result.get("evidencia_citada") or []
 if not cited or not set(cited).issubset((f.evidence or {}).keys()): raise HTTPException(422,"La evaluación no aporta evidencia válida; permanece en revisión humana")
 levels=["Baja","Media","Alta","Crítica"]; base=f.base_severity if f.base_severity in levels else f.severity; adjustment=max(-1,min(1,int(result["ajuste_severidad"])))
 if float(result['confianza'])<.85:adjustment=0
 final_index=max(0,min(len(levels)-1,levels.index(base)+adjustment)); final_severity=levels[final_index]
 f.llm_explanation=result["explicacion"]; f.recommendation=result["recomendacion"]; f.llm_confidence=round(float(result["confianza"])*100); f.severity_adjustment=adjustment; f.adjustment_reason=f"Campos citados: {', '.join(cited)}"; f.severity=final_severity; f.updated_at=datetime.now(timezone.utc)
 audit(db,p,"finding_ai_evaluation","asm",request,{"finding_id":f.id,"confidence":f.llm_confidence,"base_severity":base,"adjustment":adjustment,"final_severity":final_severity,"evidence_fields":cited}); db.commit()
 return {**serialize_finding(f,db.get(FindingAssignment,f.id)),"ai":{"adjustment":adjustment,"evidence_cited":cited,"base_severity":base,"final_severity":final_severity,"requires_review":f.llm_confidence < round(float(os.getenv("ASM_REVIEW_CONFIDENCE_THRESHOLD","0.85"))*100)}}
@app.get("/api/asm/scans")
def scans(p=Depends(require("dashboard")),db:Session=Depends(session_dep)):
 return [{"id":s.id,"started_at":s.started_at.isoformat(),"finished_at":s.finished_at.isoformat() if s.finished_at else None,"trigger":s.trigger,"domains":s.domains_scanned,"assets_found":s.assets_found,"assets_new":s.assets_new,"assets_removed":s.assets_removed,"findings_new":s.findings_new,"findings_persistent":s.findings_persistent,"findings_resolved":s.findings_resolved,"status":s.status,"source_ip":s.source_ip} for s in db.scalars(select(Scan).order_by(desc(Scan.started_at))).all()]
@app.post("/api/asm/scans")
def start_scan(body:ScanIn,request:Request,p=Depends(require("scan")),db:Session=Depends(session_dep)):
 allowed=db.scalars(select(Domain).where(Domain.enabled==True,Domain.authorization_ref.is_not(None),Domain.ids_coordinated==True)).all()
 if not allowed: raise HTTPException(409,"Escaneo bloqueado: no hay dominios habilitados con referencia de autorización documentada.")
 now=datetime.now(timezone.utc)
 if any(d.authorization_expires_at and (d.authorization_expires_at if d.authorization_expires_at.tzinfo else d.authorization_expires_at.replace(tzinfo=timezone.utc)) <= now for d in allowed): raise HTTPException(409,"Escaneo bloqueado: existe una autorización vencida.")
 if any(not d.approved_ports or not d.scan_window or not d.source_ip for d in allowed): raise HTTPException(409,"Escaneo bloqueado: puertos, ventana e IP de origen deben constar en cada dominio.")
 if os.getenv("ASM_SCAN_ENABLED","false").lower()!="true" or not os.getenv("ASM_FIXED_SOURCE_IP") or os.getenv("ASM_IDS_WINDOW_APPROVED","false").lower()!="true":
  raise HTTPException(409,"Escaneo deshabilitado. Requiere ASM_SCAN_ENABLED=true, IP fija, ventana IDS aprobada y aprobación operativa.")
 if len(allowed)>1 and not body.domain:raise HTTPException(422,'Seleccione un dominio autorizado por ejecución')
 target=normalize_domain(body.domain) if body.domain else allowed[0].domain
 if target not in {d.domain for d in allowed}:raise HTTPException(409,'Dominio fuera del alcance habilitado')
 from app.monitoring import MonitorInput
 return run_monitor(MonitorInput(mode='authorized',domain=target,justification=body.justification,confirmation='AUTORIZO-SCAN'),request,p,db)
@app.post("/api/asm/lab-observations")
def import_lab_observations(body:ObservationRunIn,request:Request,p=Depends(require("scan")),db:Session=Depends(session_dep)):
 """Import a complete, offline laboratory snapshot and calculate its inventory/finding diff."""
 roots={normalize_domain(value) for value in body.domains}
 if len(roots)!=len(body.domains): raise HTTPException(422,"Los dominios de la ejecución no deben repetirse")
 allowed={d.domain:d for d in db.scalars(select(Domain).where(Domain.domain.in_(roots),Domain.enabled==True,Domain.authorization_ref.is_not(None))).all()}
 if set(allowed)!=roots: raise HTTPException(409,"La importación exige dominios habilitados con autorización documentada")
 now=datetime.now(timezone.utc); scan=Scan(trigger="laboratory_import",domains_scanned=sorted(roots),status="running",justification=f"Importación offline: {body.source_label}"); db.add(scan); db.flush()
 existing={ (a.fqdn,a.port):a for a in db.scalars(select(Asset).where(Asset.root_domain.in_(roots))).all() }
 observed_assets={}; assets_new=assets_changed=0
 for item in body.assets:
  fqdn=normalize_domain(item.fqdn); key=(fqdn,item.port)
  if key in observed_assets: raise HTTPException(422,"Un activo no puede repetirse en la misma importación")
  root=root_for_fqdn(fqdn,roots)
  if item.ip_address:
   try: ipaddress.ip_address(item.ip_address)
   except ValueError: raise HTTPException(422,"Dirección IP no válida")
  asset=existing.get(key)
  if not asset:
   asset=Asset(root_domain=root,fqdn=fqdn,port=item.port,protocol=item.protocol,ip_address=item.ip_address,http_status=item.http_status,title=item.title,technologies=item.technologies,tls_expires_at=item.tls_expires_at,is_inventoried=item.is_inventoried,status="active",last_change="new",first_seen=now,last_seen=now); db.add(asset); assets_new+=1
  else:
   before=asset_signature(asset)
   asset.root_domain=root; asset.protocol=item.protocol; asset.ip_address=item.ip_address; asset.http_status=item.http_status; asset.title=item.title; asset.technologies=item.technologies; asset.tls_expires_at=item.tls_expires_at; asset.is_inventoried=item.is_inventoried; asset.status="active"; asset.last_seen=now
   asset.last_change="changed" if before!=asset_signature(asset) else "persistent"
   assets_changed+=int(asset.last_change=="changed")
  observed_assets[key]=asset
 db.flush()
 for (fqdn,port),asset in observed_assets.items():
  snapshot_payload={"ip_address":asset.ip_address,"http_status":asset.http_status,"title":asset.title,"technologies":asset.technologies,"tls_expires_at":asset.tls_expires_at.isoformat() if asset.tls_expires_at else None,"source_label":body.source_label}
  db.add(ScanAssetSnapshot(scan_id=scan.id,asset_id=asset.id,root_domain=asset.root_domain,fqdn=fqdn,port=port,protocol=asset.protocol,signature=hashlib.sha256(json.dumps(snapshot_payload,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),observed=True,payload=snapshot_payload,created_at=now))
 removed=0
 for key,asset in existing.items():
  if body.complete and key not in observed_assets and asset.status=="active": asset.status="removed"; asset.last_change="removed"; removed+=1
 asset_ids={asset.id for asset in observed_assets.values()} | {asset.id for asset in existing.values()}
 observed_fingerprints=set(); findings_new=findings_persistent=0; new_findings=[]
 for item in body.findings:
  fqdn=normalize_domain(item.fqdn); key=(fqdn,item.port); asset=observed_assets.get(key)
  if not asset: raise HTTPException(422,"Cada hallazgo debe referenciar un activo presente en la misma importación")
  fp=fingerprint_for(asset.id,item.category,item.evidence); observed_fingerprints.add(fp)
  finding=db.scalar(select(Finding).where(Finding.fingerprint==fp,Finding.status.not_in(("resuelto","falso_positivo"))).order_by(desc(Finding.created_at)))
  if finding:
   finding.scan_id=scan.id; finding.diff_state="persistent"; finding.severity=item.severity; finding.base_severity=item.base_severity or item.severity; finding.severity_adjustment=item.severity_adjustment; finding.evidence=item.evidence; finding.llm_explanation=item.explanation; finding.recommendation=item.recommendation; finding.llm_confidence=round(item.confidence*100); finding.updated_at=now; findings_persistent+=1
  else:
   finding=Finding(asset_id=asset.id,scan_id=scan.id,fingerprint=fp,category=item.category,severity=item.severity,base_severity=item.base_severity or item.severity,severity_adjustment=item.severity_adjustment,evidence=item.evidence,llm_explanation=item.explanation,recommendation=item.recommendation,llm_confidence=round(item.confidence*100),diff_state="new",status="nuevo",created_at=now,updated_at=now); db.add(finding); new_findings.append(finding); findings_new+=1
  db.flush(); db.add(ScanFindingSnapshot(scan_id=scan.id,finding_id=finding.id,fingerprint=fp,category=item.category,severity=item.severity,payload={"evidence":item.evidence,"confidence":item.confidence,"source_label":body.source_label},created_at=now))
 db.flush(); settings=automation_settings(db)
 if settings["enabled"]:
  for finding in new_findings:
   urgent=finding.severity in ("Crítica","Alta") or any(word in finding.category.lower() for word in ("login","panel","certificado"))
   if not urgent: continue
   payload={"finding_id":finding.id,"category":finding.category,"severity":finding.severity,"scan_id":scan.id,"delivery":"not_sent"}
   for channel in settings["channels"]: db.add(Notification(scan_id=scan.id,finding_id=finding.id,channel=channel,status="queued",payload=payload))
   if settings["create_tickets"]: db.add(Ticket(finding_id=finding.id,provider=settings["ticket_provider"],status="pending"))
 findings_resolved=0
 if asset_ids and body.complete:
  active_findings=db.scalars(select(Finding).where(Finding.asset_id.in_(asset_ids),Finding.status.not_in(("resuelto","falso_positivo")))).all()
  for finding in active_findings:
   if finding.fingerprint not in observed_fingerprints: finding.status="resuelto"; finding.diff_state="resolved"; finding.updated_at=now; findings_resolved+=1
 scan.finished_at=now; scan.status="completed" if body.complete else "partial"; scan.assets_found=len(observed_assets); scan.assets_new=assets_new; scan.assets_removed=removed; scan.findings_new=findings_new; scan.findings_persistent=findings_persistent; scan.findings_resolved=findings_resolved
 audit(db,p,"laboratory_observations_import","asm",request,{"scan_id":scan.id,"source_label":body.source_label,"assets":len(observed_assets),"findings":len(body.findings)})
 db.commit()
 return {"scan_id":scan.id,"status":scan.status,"assets":{"total":len(observed_assets),"new":assets_new,"changed":assets_changed,"removed":removed},"findings":{"new":findings_new,"persistent":findings_persistent,"resolved":findings_resolved}}
@app.get("/api/asm/scans/{scan_id}/diff")
def scan_diff(scan_id:int,p=Depends(require("dashboard")),db:Session=Depends(session_dep)):
 s=db.get(Scan,scan_id)
 if not s:raise HTTPException(404,"Escaneo no encontrado")
 asset_snapshots=db.scalars(select(ScanAssetSnapshot).where(ScanAssetSnapshot.scan_id==scan_id)).all(); finding_snapshots=db.scalars(select(ScanFindingSnapshot).where(ScanFindingSnapshot.scan_id==scan_id)).all()
 return {"scan":scan_id,"complete":s.status=="completed","assets":{"new":s.assets_new,"removed":s.assets_removed,"total":s.assets_found,"snapshots":len(asset_snapshots)},"findings":{"new":s.findings_new,"persistent":s.findings_persistent,"resolved":s.findings_resolved,"snapshots":len(finding_snapshots)}}

@app.get("/api/asm/scope")
def scope(p=Depends(require("scope_write")),db:Session=Depends(session_dep)):
 return [{"id":d.id,"domain":d.domain,"enabled":d.enabled,"authorization_ref":d.authorization_ref,"owner":d.owner,"authorization_expires_at":d.authorization_expires_at.isoformat() if d.authorization_expires_at else None,"approved_ports":d.approved_ports or [],"ids_coordinated":d.ids_coordinated,"scan_window":d.scan_window,"source_ip":d.source_ip} for d in db.scalars(select(Domain).order_by(Domain.domain)).all()]
def normalize_domain(value:str)->str:
 d=value.strip().lower().rstrip(".")
 if len(d)>253 or not re.fullmatch(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}",d):raise HTTPException(422,"Dominio no válido")
 return d
@app.post("/api/asm/scope")
def add_scope(body:DomainIn,request:Request,p=Depends(require("scope_write")),db:Session=Depends(session_dep)):
 d=normalize_domain(body.domain)
 if db.scalar(select(Domain).where(Domain.domain==d)):raise HTTPException(409,"Dominio ya registrado")
 if any(port not in {80,443,8080,8443} for port in body.approved_ports): raise HTTPException(422,"Solo se permiten puertos web/TLS aprobados")
 if body.source_ip:
  try: ipaddress.ip_address(body.source_ip)
  except ValueError: raise HTTPException(422,"IP de origen no válida")
 entry=Domain(domain=d,enabled=body.enabled,authorization_ref=body.authorization_ref,owner=body.owner,authorization_expires_at=body.authorization_expires_at,approved_ports=body.approved_ports,ids_coordinated=body.ids_coordinated,scan_window=body.scan_window,source_ip=body.source_ip);db.add(entry);audit(db,p,"scope_domain_add","asm",request,{"domain":d,"enabled":body.enabled,"authorization_ref":body.authorization_ref});db.commit();return {"id":entry.id,"domain":entry.domain,"enabled":entry.enabled}
@app.put("/api/asm/scope/{domain_id}")
def update_scope(domain_id:int,body:DomainIn,request:Request,p=Depends(require("scope_write")),db:Session=Depends(session_dep)):
 entry=db.get(Domain,domain_id)
 if not entry: raise HTTPException(404,"Dominio no encontrado")
 normalized=normalize_domain(body.domain)
 duplicate=db.scalar(select(Domain).where(Domain.domain==normalized,Domain.id!=domain_id))
 if duplicate: raise HTTPException(409,"Dominio ya registrado")
 if any(port not in {80,443,8080,8443} for port in body.approved_ports): raise HTTPException(422,"Solo se permiten puertos web/TLS aprobados")
 if body.source_ip:
  try: ipaddress.ip_address(body.source_ip)
  except ValueError: raise HTTPException(422,"IP de origen no válida")
 before={"domain":entry.domain,"enabled":entry.enabled,"authorization_ref":entry.authorization_ref}
 for field in ("authorization_ref","owner","enabled","authorization_expires_at","approved_ports","ids_coordinated","scan_window","source_ip"): setattr(entry,field,getattr(body,field))
 entry.domain=normalized; audit(db,p,"scope_domain_update","asm",request,{"domain_id":domain_id,"before":before,"enabled":entry.enabled}); db.commit(); return {"id":entry.id,"domain":entry.domain,"enabled":entry.enabled}
@app.get("/api/users")
def users(p=Depends(require("users")),db:Session=Depends(session_dep)):
 return [serialize_user(u,db.get(UserProfile,u.id)) for u in db.scalars(select(User).order_by(User.username)).all()]
@app.post("/api/users")
def create_user(body:UserCreate,request:Request,p=Depends(require("users")),db:Session=Depends(session_dep)):
 if db.scalar(select(User).where(User.username==body.username)):raise HTTPException(409,"Usuario ya existe")
 u=User(username=body.username,full_name=body.full_name,password_hash=hasher.hash(body.password),role=body.role);db.add(u);db.flush();db.add(UserProfile(user_id=u.id));audit(db,p,"user_create","users",request,{"username":u.username,"role":u.role});db.commit();return serialize_user(u,db.get(UserProfile,u.id))
@app.patch("/api/users/{user_id}")
def update_user(user_id:int,body:UserUpdate,request:Request,p=Depends(require("users")),db:Session=Depends(session_dep)):
 u=db.get(User,user_id)
 if not u: raise HTTPException(404,"Usuario no encontrado")
 if user_id==p["uid"] and body.active is False: raise HTTPException(409,"No puede desactivar su propia cuenta")
 changes={}
 for field in ("full_name","role","active"):
  value=getattr(body,field)
  if value is not None and value!=getattr(u,field): changes[field]=[getattr(u,field),value]; setattr(u,field,value)
 if not changes: return serialize_user(u,db.get(UserProfile,u.id))
 audit(db,p,"user_update","users",request,{"user_id":u.id,"changes":changes}); db.commit(); return serialize_user(u,db.get(UserProfile,u.id))
@app.get("/api/users/assignable")
def assignable_users(p=Depends(require("findings_write")),db:Session=Depends(session_dep)):
 return [{"id":u.id,"name":u.full_name,"role":u.role} for u in db.scalars(select(User).where(User.active==True).order_by(User.full_name)).all()]
@app.get("/api/automation/settings")
def get_automation_settings(p=Depends(require("automation")),db:Session=Depends(session_dep)):
 return automation_settings(db)
@app.put("/api/automation/settings")
def update_automation_settings(body:AutomationSettingsIn,request:Request,p=Depends(require("automation")),db:Session=Depends(session_dep)):
 value=body.model_dump()
 if "outbox" not in value["channels"]: value["channels"].insert(0,"outbox")
 db.merge(Setting(key=AUTOMATION_SETTINGS_KEY,value=value)); audit(db,p,"automation_settings_update","automation",request,{"enabled":value["enabled"],"channels":value["channels"],"create_tickets":value["create_tickets"]}); db.commit(); return value
@app.get("/api/automation/outbox")
def automation_outbox(status:Optional[str]=None,limit:int=100,p=Depends(require("alerts")),db:Session=Depends(session_dep)):
 q=select(Notification).order_by(desc(Notification.created_at)).limit(max(1,min(500,limit)))
 if status: q=select(Notification).where(Notification.status==status).order_by(desc(Notification.created_at)).limit(max(1,min(500,limit)))
 return [{"id":n.id,"scan_id":n.scan_id,"finding_id":n.finding_id,"channel":n.channel,"status":n.status,"payload":n.payload,"created_at":n.created_at.isoformat(),"acknowledged_at":n.acknowledged_at.isoformat() if n.acknowledged_at else None,"acknowledged_by":n.acknowledged_by} for n in db.scalars(q).all()]
@app.post("/api/automation/outbox/{notification_id}/acknowledge")
def acknowledge_notification(notification_id:int,body:NotificationAcknowledge,request:Request,p=Depends(require("alerts")),db:Session=Depends(session_dep)):
 notification=db.get(Notification,notification_id)
 if not notification: raise HTTPException(404,"Alerta no encontrada")
 notification.status="acknowledged"; notification.acknowledged_at=datetime.now(timezone.utc); notification.acknowledged_by=p["username"]
 if body.note: notification.payload={**(notification.payload or {}),"acknowledgement_note":body.note}
 audit(db,p,"notification_acknowledged","automation",request,{"notification_id":notification.id}); db.commit(); return {"id":notification.id,"status":notification.status}
@app.get("/api/tickets")
def tickets(status:Optional[str]=None,p=Depends(require("alerts")),db:Session=Depends(session_dep)):
 q=select(Ticket).order_by(desc(Ticket.created_at))
 if status: q=q.where(Ticket.status==status)
 return [{"id":t.id,"finding_id":t.finding_id,"provider":t.provider,"external_id":t.external_id,"status":t.status,"url":t.url,"created_at":t.created_at.isoformat()} for t in db.scalars(q).all()]
@app.post("/api/tickets")
def create_ticket(body:TicketCreate,request:Request,p=Depends(require("alerts")),db:Session=Depends(session_dep)):
 if not db.get(Finding,body.finding_id): raise HTTPException(404,"Hallazgo no encontrado")
 ticket=Ticket(finding_id=body.finding_id,provider=body.provider,external_id=body.external_id,status="pending",url=body.url); db.add(ticket); db.flush(); audit(db,p,"ticket_create","automation",request,{"ticket_id":ticket.id,"finding_id":body.finding_id,"provider":body.provider}); db.commit(); return {"id":ticket.id,"status":ticket.status,"provider":ticket.provider}
@app.post("/api/internal/log")
def automation_service_log(body:AutomationLogIn,request:Request,authorization:Optional[str]=Header(default=None),db:Session=Depends(session_dep)):
 service_token=os.getenv("ASM_SERVICE_TOKEN")
 supplied=authorization.removeprefix("Bearer ") if authorization else ""
 if not service_token or not hmac.compare_digest(supplied,service_token): raise HTTPException(401,"Token de servicio inválido")
 db.add(Audit(username="automation",role="Servicio",action=body.action,module="automation",ip=request.client.host if request.client else None,details={"execution_id":body.execution_id,"status":body.status,**body.details})); db.commit(); return {"ok":True}
@app.get("/api/audit")
def audit_log(limit:int=100,action:Optional[str]=None,module:Optional[str]=None,p=Depends(require("audit")),db:Session=Depends(session_dep)):
 limit=max(1,min(500,limit));q=select(Audit).order_by(desc(Audit.ts)).limit(limit)
 if action:q=select(Audit).where(Audit.action==action).order_by(desc(Audit.ts)).limit(limit)
 if module:q=select(Audit).where(Audit.module==module).order_by(desc(Audit.ts)).limit(limit)
 return [{"id":a.id,"ts":a.ts.isoformat(),"username":a.username,"role":a.role,"action":a.action,"module":a.module,"ip":a.ip,"details":a.details} for a in db.scalars(q).all()]
@app.get("/api/audit/export")
def audit_export(limit:int=500,p=Depends(require("audit")),db:Session=Depends(session_dep)):
 rows=db.scalars(select(Audit).order_by(desc(Audit.ts)).limit(max(1,min(5000,limit)))).all(); out=io.StringIO(); writer=csv.writer(out); writer.writerow(["id","timestamp","user","role","action","module","ip","details"])
 for a in rows: writer.writerow([a.id,a.ts.isoformat(),a.username or "",a.role or "",a.action,a.module,a.ip or "",json.dumps(a.details or {},ensure_ascii=False)])
 return Response(out.getvalue(),media_type="text/csv; charset=utf-8",headers={"Content-Disposition":"attachment; filename=asm-audit.csv"})
@app.get("/api/asm/reports/{report_ref}")
def report(report_ref:str,request:Request,format:Optional[Literal["xlsx","docx","pdf"]]=None,p=Depends(require("reports")),db:Session=Depends(session_dep)):
 requested_scan=None
 if report_ref.isdigit():
  requested_scan=db.get(Scan,int(report_ref))
  if not requested_scan: raise HTTPException(404,"Escaneo no encontrado")
  if not format: raise HTTPException(422,"Debe indicar format=pdf, xlsx o docx")
  kind=format
 elif report_ref in ("xlsx","docx","pdf") and format is None: kind=report_ref
 else: raise HTTPException(422,"Formato de reporte no válido")
 assets_rows=db.scalars(select(Asset).order_by(Asset.root_domain,Asset.fqdn,Asset.port)).all(); finding_rows=db.scalars(select(Finding).order_by(desc(Finding.created_at))).all(); latest=requested_scan or db.scalar(select(Scan).order_by(desc(Scan.started_at)).limit(1)); stamp=datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
 assignments={a.finding_id:a for a in db.scalars(select(FindingAssignment)).all()}; users={u.id:u.full_name for u in db.scalars(select(User)).all()}; comment_counts={f.id:0 for f in finding_rows}
 for comment in db.scalars(select(FindingComment)).all():
  if comment.finding_id in comment_counts: comment_counts[comment.finding_id]+=1
 scan_label=f"Ejecución #{latest.id}" if latest else "Sin ejecución registrada"; summary={"activos":len([a for a in assets_rows if a.status=="active"]),"hallazgos":len(finding_rows),"abiertos":sum(f.status in ("nuevo","abierto","en_remediacion") for f in finding_rows),"scan":scan_label}
 audit(db,p,"report_download","reports",request,{"format":kind,"identifier":stamp,"scan_id":latest.id if latest else None}); db.commit()
 if kind=="xlsx":
  from openpyxl import Workbook
  from openpyxl.styles import Font, PatternFill
  wb=Workbook(); overview=wb.active; overview.title="Resumen"; overview.append(["ASM-Lite", "Informe operacional"]); overview.append(["Identificador",stamp]); overview.append(["Trazabilidad",scan_label]); overview.append(["Activos activos",summary["activos"]]); overview.append(["Hallazgos abiertos",summary["abiertos"]])
  ws=wb.create_sheet("Activos"); ws.append(["ID","Dominio raíz","FQDN","IP","Puerto","Protocolo","HTTP","Tecnologías","Estado","Diff","Visto por última vez"])
  for a in assets_rows: ws.append([a.id,a.root_domain,a.fqdn,a.ip_address,a.port,a.protocol,a.http_status,", ".join(map(str,a.technologies or [])),a.status,a.last_change,a.last_seen.isoformat() if a.last_seen else ""])
  fs=wb.create_sheet("Hallazgos"); fs.append(["ID","Activo","Categoría","Severidad","Estado","Diff","Confianza","Responsable","Revisado por","Comentarios","Evidencia","Recomendación"])
  for f in finding_rows:
   assignment=assignments.get(f.id); fs.append([f.id,f.asset_id,f.category,f.severity,f.status,f.diff_state,f.llm_confidence/100,users.get(assignment.user_id,"Sin asignar") if assignment else "Sin asignar",f.reviewed_by or "",comment_counts[f.id],json.dumps(f.evidence,ensure_ascii=False),f.recommendation])
  for sheet in wb.worksheets:
   for cell in sheet[1]: cell.font=Font(bold=True,color="FFFFFF"); cell.fill=PatternFill("solid",fgColor="17365D")
   sheet.freeze_panes="A2"; sheet.auto_filter.ref=sheet.dimensions
   for column in sheet.columns: sheet.column_dimensions[column[0].column_letter].width=min(55,max(12,max(len(str(c.value or "")) for c in column)+2))
  out=io.BytesIO(); wb.save(out); return Response(out.getvalue(),media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",headers={"Content-Disposition":f'attachment; filename="asm-{stamp}.xlsx"'})
 if kind=="docx":
  from docx import Document
  doc=Document(); doc.add_heading("ASM Lite Informe técnico",0); doc.add_paragraph(f"Generado: {datetime.now(timezone.utc).isoformat()} | Identificador: {stamp} | {scan_label}"); doc.add_heading("Alcance y metodología",1); doc.add_paragraph("Informe generado desde registros persistidos. Las importaciones de laboratorio procesan evidencia offline; el escaneo de red permanece deshabilitado hasta autorización, coordinación IDS y aprobación operativa."); doc.add_heading("Resumen",1); doc.add_paragraph(f"Activos activos: {summary['activos']}. Hallazgos: {summary['hallazgos']}. Hallazgos abiertos o en remediación: {summary['abiertos']}.")
  doc.add_heading("Inventario",1)
  for a in assets_rows: doc.add_paragraph(f"{a.fqdn}:{a.port} | {a.status} | diff {a.last_change} | tecnologías: {', '.join(map(str,a.technologies or [])) or 'sin datos'}",style="List Bullet")
  doc.add_heading("Hallazgos y recomendaciones",1)
  for f in finding_rows:
   assignment=assignments.get(f.id); owner=users.get(assignment.user_id,"Sin asignar") if assignment else "Sin asignar"; doc.add_heading(f"{f.severity} | {f.category}",2); doc.add_paragraph(f"Estado: {f.status}. Diff: {f.diff_state}. Confianza: {f.llm_confidence}%. Responsable: {owner}. Comentarios: {comment_counts[f.id]}."); doc.add_paragraph(f"Evidencia: {json.dumps(f.evidence,ensure_ascii=False)}"); doc.add_paragraph(f"Análisis: {f.llm_explanation}"); doc.add_paragraph(f"Recomendación: {f.recommendation}")
  out=io.BytesIO(); doc.save(out); return Response(out.getvalue(),media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",headers={"Content-Disposition":f'attachment; filename="asm-{stamp}.docx"'})
 from reportlab.lib import colors
 from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
 from reportlab.lib.pagesizes import A4
 from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
 from reportlab.lib.units import mm
 from reportlab.platypus import HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

 navy=colors.HexColor("#0A2540"); navy_2=colors.HexColor("#123B5D"); cyan=colors.HexColor("#13B8A6")
 ink=colors.HexColor("#172B3A"); muted=colors.HexColor("#607485"); line=colors.HexColor("#D9E4EA"); surface=colors.HexColor("#F3F7F9")
 severity_colors={"Crítica":colors.HexColor("#B42318"),"Critica":colors.HexColor("#B42318"),"Alta":colors.HexColor("#D92D20"),"Media":colors.HexColor("#F79009"),"Baja":colors.HexColor("#1570EF"),"Informativa":colors.HexColor("#667085")}
 styles=getSampleStyleSheet()
 title_style=ParagraphStyle("ReportTitle",parent=styles["Title"],fontName="Helvetica-Bold",fontSize=23,leading=27,textColor=colors.white,spaceAfter=4)
 hero_meta=ParagraphStyle("HeroMeta",parent=styles["Normal"],fontName="Helvetica",fontSize=8.5,leading=12,textColor=colors.HexColor("#C8E2EC"))
 eyebrow=ParagraphStyle("Eyebrow",parent=styles["Normal"],fontName="Helvetica-Bold",fontSize=8,leading=10,textColor=cyan,spaceAfter=5)
 section=ParagraphStyle("Section",parent=styles["Heading2"],fontName="Helvetica-Bold",fontSize=14,leading=18,textColor=navy,spaceBefore=10,spaceAfter=7)
 body=ParagraphStyle("Body",parent=styles["BodyText"],fontName="Helvetica",fontSize=8.5,leading=12,textColor=ink)
 small=ParagraphStyle("Small",parent=body,fontSize=7.3,leading=9.5,textColor=muted)
 table_head=ParagraphStyle("TableHead",parent=small,fontName="Helvetica-Bold",textColor=colors.white,alignment=TA_LEFT)
 table_text=ParagraphStyle("TableText",parent=small,textColor=ink)
 kpi_value=ParagraphStyle("KpiValue",parent=styles["Normal"],fontName="Helvetica-Bold",fontSize=19,leading=21,textColor=navy,alignment=TA_CENTER)
 kpi_label=ParagraphStyle("KpiLabel",parent=styles["Normal"],fontName="Helvetica-Bold",fontSize=7,leading=9,textColor=muted,alignment=TA_CENTER)
 badge_text=ParagraphStyle("Badge",parent=small,fontName="Helvetica-Bold",fontSize=7,textColor=colors.white,alignment=TA_CENTER)

 out=io.BytesIO(); page_w,page_h=A4
 doc=SimpleDocTemplate(out,pagesize=A4,leftMargin=17*mm,rightMargin=17*mm,topMargin=15*mm,bottomMargin=18*mm,title="ASM Lite - Informe ejecutivo",author="ASM Lite")
 asset_by_id={a.id:a for a in assets_rows}; severity_order={"Crítica":0,"Critica":0,"Alta":1,"Media":2,"Baja":3,"Informativa":4}
 sorted_findings=sorted(finding_rows,key=lambda f:(severity_order.get(f.severity,9),0 if f.status in ("nuevo","abierto","en_remediacion") else 1,-f.id))
 severity_counts={name:sum(1 for f in finding_rows if f.severity in aliases) for name,aliases in (("Crítica",("Crítica","Critica")),("Alta",("Alta",)),("Media",("Media",)),("Baja",("Baja",)),("Informativa",("Informativa",)))}
 active_high=sum(1 for f in finding_rows if f.severity in ("Crítica","Critica","Alta") and f.status in ("nuevo","abierto","en_remediacion"))
 scan_status=(latest.status.capitalize() if latest and latest.status else "Sin datos")

 def esc(value:Any)->str:
  import html
  return html.escape(str(value if value not in (None,"") else "-"))
 def p(value:Any,style=table_text): return Paragraph(esc(value),style)
 def page_chrome(pdf,document):
  pdf.saveState(); pdf.setStrokeColor(line); pdf.setLineWidth(.5); pdf.line(17*mm,13*mm,page_w-17*mm,13*mm)
  pdf.setFont("Helvetica",7); pdf.setFillColor(muted); pdf.drawString(17*mm,8.5*mm,f"ASM Lite | Informe {stamp}"); pdf.drawRightString(page_w-17*mm,8.5*mm,f"Página {document.page}")
  if document.page>1:
   pdf.setFillColor(navy); pdf.rect(0,page_h-10*mm,page_w,10*mm,fill=1,stroke=0); pdf.setFont("Helvetica-Bold",8); pdf.setFillColor(colors.white); pdf.drawString(17*mm,page_h-6.5*mm,"ASM LITE  /  SUPERFICIE DE ATAQUE")
  pdf.restoreState()

 story=[]
 hero_left=[Paragraph("INFORME EJECUTIVO DE SEGURIDAD",eyebrow),Paragraph("ASM Lite",title_style),Paragraph("Visibilidad priorizada de la superficie de ataque",hero_meta),Spacer(1,3*mm),Paragraph(f"ID {stamp}  |  {esc(scan_label)}",hero_meta)]
 hero_right=[Paragraph("OPERACIÓN LOCAL",ParagraphStyle("HeroChip",parent=badge_text,fontSize=7.5,leading=10)),Spacer(1,10*mm),Paragraph(datetime.now(timezone.utc).strftime("Generado %d/%m/%Y<br/>%H:%M UTC"),ParagraphStyle("HeroDate",parent=hero_meta,alignment=TA_RIGHT))]
 hero=Table([[hero_left,hero_right]],colWidths=[125*mm,38*mm],rowHeights=[51*mm])
 hero.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),navy),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(0,0),11*mm),("RIGHTPADDING",(1,0),(1,0),8*mm),("BACKGROUND",(1,0),(1,0),navy_2),("BOX",(0,0),(-1,-1),0,navy)])); story.extend([hero,Spacer(1,7*mm)])

 kpis=[("ACTIVOS ACTIVOS",summary["activos"],cyan),("HALLAZGOS ABIERTOS",summary["abiertos"],colors.HexColor("#1570EF")),("RIESGO ALTO ACTIVO",active_high,severity_colors["Alta"]),("HALLAZGOS TOTALES",summary["hallazgos"],colors.HexColor("#7F56D9"))]
 kpi_cells=[]
 for label,value,accent in kpis:
  cell=Table([[""],[Paragraph(str(value),kpi_value)],[Paragraph(label,kpi_label)]],colWidths=[39.5*mm],rowHeights=[2*mm,12*mm,9*mm])
  cell.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),colors.white),("BACKGROUND",(0,0),(0,0),accent),("BOX",(0,0),(-1,-1),.6,line),("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(-1,-1),2*mm),("RIGHTPADDING",(0,0),(-1,-1),2*mm)])); kpi_cells.append(cell)
 kpi_table=Table([kpi_cells],colWidths=[41.2*mm]*4,hAlign="LEFT"); kpi_table.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),1.7*mm)])); story.extend([kpi_table,Spacer(1,6*mm)])

 story.extend([Paragraph("PANORAMA DE RIESGO",eyebrow),Paragraph("Distribución por severidad",section)])
 max_count=max([1,*severity_counts.values()]); bars=[]
 for label in ("Crítica","Alta","Media","Baja","Informativa"):
  count=severity_counts[label]; filled=max(1,round(72*mm*count/max_count)) if count else 0
  bar=Table([["",""]],colWidths=[filled,max(1,72*mm-filled)],rowHeights=[3.2*mm])
  bar.setStyle(TableStyle([("BACKGROUND",(0,0),(0,0),severity_colors[label]),("BACKGROUND",(1,0),(1,0),colors.HexColor("#E9F0F4")),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0)]))
  bars.append([p(label,ParagraphStyle(f"Sev{label}",parent=small,fontName="Helvetica-Bold",textColor=severity_colors[label])),bar,p(count,ParagraphStyle(f"Count{label}",parent=small,fontName="Helvetica-Bold",alignment=TA_RIGHT,textColor=ink))])
 severity_table=Table(bars,colWidths=[22*mm,73*mm,9*mm],rowHeights=[7*mm]*5)
 severity_table.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),1*mm)]))
 scope_text="<b>Origen de la evidencia.</b> Este informe se genera desde registros persistidos e importaciones autorizadas. El escaneo activo de red permanece deshabilitado hasta contar con autorización formal y coordinación operativa."
 scan_text=f"<b>Última ejecución</b><br/>{esc(scan_label)}<br/>Estado: {esc(scan_status)}<br/>Activos detectados: {latest.assets_found if latest else 0}<br/>Hallazgos nuevos: {latest.findings_new if latest else 0}"
 scope_box=Table([[Paragraph(scope_text,body)],[Spacer(1,2*mm)],[Paragraph(scan_text,small)]],colWidths=[52*mm])
 scope_box.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),surface),("BOX",(0,0),(-1,-1),.7,line),("LINEBEFORE",(0,0),(0,-1),3,cyan),("LEFTPADDING",(0,0),(-1,-1),5*mm),("RIGHTPADDING",(0,0),(-1,-1),5*mm),("TOPPADDING",(0,0),(-1,-1),4*mm),("BOTTOMPADDING",(0,-1),(-1,-1),4*mm)]))
 risk_row=Table([[severity_table,scope_box]],colWidths=[108*mm,55*mm]); risk_row.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(0,0),5*mm),("RIGHTPADDING",(1,0),(1,0),0)])); story.extend([risk_row,Spacer(1,5*mm),HRFlowable(width="100%",thickness=.6,color=line),Spacer(1,2*mm)])

 story.extend([Paragraph("HALLAZGOS PRIORIZADOS",eyebrow),Paragraph("Exposición que requiere atención",section)])
 finding_data=[[Paragraph("SEV.",table_head),Paragraph("ACTIVO",table_head),Paragraph("CATEGORÍA",table_head),Paragraph("ESTADO",table_head),Paragraph("ACCION RECOMENDADA",table_head)]]
 for f in sorted_findings:
  asset=asset_by_id.get(f.asset_id); sev_color=severity_colors.get(f.severity,muted)
  finding_data.append([Paragraph(esc(f.severity).upper(),badge_text),p(f"{asset.fqdn}:{asset.port}" if asset else f"Activo #{f.asset_id}"),p(f.category),p(str(f.status).replace("_"," ").title()),p(f.recommendation)])
 findings_table=Table(finding_data,colWidths=[17*mm,35*mm,31*mm,24*mm,56*mm],repeatRows=1,hAlign="LEFT")
 finding_style=[("BACKGROUND",(0,0),(-1,0),navy_2),("VALIGN",(0,0),(-1,-1),"TOP"),("GRID",(0,0),(-1,-1),.35,line),("LEFTPADDING",(0,0),(-1,-1),2.2*mm),("RIGHTPADDING",(0,0),(-1,-1),2.2*mm),("TOPPADDING",(0,0),(-1,-1),2.2*mm),("BOTTOMPADDING",(0,0),(-1,-1),2.2*mm)]
 for idx,f in enumerate(sorted_findings,1):
  finding_style.extend([("BACKGROUND",(0,idx),(0,idx),severity_colors.get(f.severity,muted)),("BACKGROUND",(1,idx),(-1,idx),colors.white if idx%2 else surface)])
 findings_table.setStyle(TableStyle(finding_style)); story.extend([findings_table,Spacer(1,7*mm)])

 story.extend([Paragraph("INVENTARIO OBSERVADO",eyebrow),Paragraph("Activos incluidos en el informe",section)])
 asset_data=[[Paragraph("ACTIVO",table_head),Paragraph("IP / PUERTO",table_head),Paragraph("PROTOCOLO",table_head),Paragraph("TECNOLOGÍAS",table_head),Paragraph("ESTADO",table_head),Paragraph("CAMBIO",table_head)]]
 for a in assets_rows:
  asset_data.append([p(a.fqdn),p(f"{a.ip_address or '-'} : {a.port}"),p(str(a.protocol).upper()),p(", ".join(map(str,a.technologies or [])) or "Sin identificar"),p(str(a.status).title()),p(str(a.last_change).replace("_"," ").title())])
 assets_table=Table(asset_data,colWidths=[39*mm,30*mm,20*mm,38*mm,20*mm,16*mm],repeatRows=1,hAlign="LEFT")
 asset_style=[("BACKGROUND",(0,0),(-1,0),navy_2),("VALIGN",(0,0),(-1,-1),"TOP"),("GRID",(0,0),(-1,-1),.35,line),("LEFTPADDING",(0,0),(-1,-1),2.2*mm),("RIGHTPADDING",(0,0),(-1,-1),2.2*mm),("TOPPADDING",(0,0),(-1,-1),2.2*mm),("BOTTOMPADDING",(0,0),(-1,-1),2.2*mm)]
 for idx in range(1,len(asset_data)): asset_style.append(("BACKGROUND",(0,idx),(-1,idx),colors.white if idx%2 else surface))
 assets_table.setStyle(TableStyle(asset_style)); story.extend([assets_table,Spacer(1,6*mm),Paragraph("Criterio de lectura",section),Paragraph("Priorice los hallazgos críticos y altos que continúan abiertos o en remediación. Valide cada evidencia con el propietario del activo antes de ejecutar cambios. Los resultados reflejan la información disponible al momento de generar este documento.",body)])

 doc.build(story,onFirstPage=page_chrome,onLaterPages=page_chrome)
 return Response(out.getvalue(),media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="asm-{stamp}.pdf"'})

import sys
from app.local_automation import register as register_local_automation
register_local_automation(sys.modules[__name__])
from app.ml_api import register as register_ml
register_ml(sys.modules[__name__])
from app.monitoring import register as register_monitoring
register_monitoring(sys.modules[__name__])
from app.ai_experiments import register as register_ai_experiments
register_ai_experiments(sys.modules[__name__])

@app.get('/api/asm/assignees')
def assignees(p=Depends(require('findings_read')),db:Session=Depends(session_dep)):
 return [{'id':u.id,'full_name':u.full_name,'role':u.role} for u in db.scalars(select(User).where(User.active==True,User.role.in_(['Administrador','Analista'])))]

from app.chat import register as register_chat
register_chat(sys.modules[__name__])
from app.tranco import register as register_tranco
register_tranco(sys.modules[__name__])
