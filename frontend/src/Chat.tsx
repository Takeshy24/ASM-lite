import {useEffect,useRef,useState} from 'react';
import {api} from './api';
import {t,language} from './locale';
type SpeechResult={results:{[n:number]:{[n:number]:{transcript:string}}}};
type Recognition={lang:string;continuous:boolean;interimResults:boolean;onresult:((e:SpeechResult)=>void)|null;onerror:((e:{error:string})=>void)|null;onend:(()=>void)|null;start:()=>void;stop:()=>void};
export default function Chat(){
 const [messages,setMessages]=useState<{role:string;text:string}[]>([]),[draft,setDraft]=useState(''),[busy,setBusy]=useState(false),[error,setError]=useState(''),[listening,setListening]=useState(false),[speak,setSpeak]=useState(false),[voiceConsent,setVoiceConsent]=useState(false);
 const mode=useRef('text'),recognition=useRef<Recognition>();
 useEffect(()=>()=>{recognition.current?.stop();window.speechSynthesis?.cancel()},[]);
 function record(){
  const w=window as unknown as {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition};const Constructor=w.SpeechRecognition||w.webkitSpeechRecognition;
  if(!Constructor){setError(t('Tu navegador no admite dictado. Puedes escribir.'));return}
  if(listening){recognition.current?.stop();return}
  const r=new Constructor();recognition.current=r;r.lang=language()==='en'?'en-US':'es-PE';r.continuous=false;r.interimResults=false;
  r.onresult=e=>{setDraft(e.results[0][0].transcript);mode.current='voice'};r.onerror=e=>{setError(t('No se pudo usar el micrófono.')+' '+e.error);setListening(false)};r.onend=()=>setListening(false);
  try{r.start();setListening(true);setError('')}catch{setError(t('No se pudo usar el micrófono.'))}
 }
 async function send(){if(!draft.trim()||busy)return;const message=draft;setDraft('');setBusy(true);setError('');setMessages(v=>[...v,{role:'user',text:message}]);try{const result=await api<{answer:string}>('/api/chat',{method:'POST',body:JSON.stringify({message,language:language(),input_mode:mode.current})});setMessages(v=>[...v,{role:'assistant',text:result.answer}]);if(speak&&'speechSynthesis'in window){const u=new SpeechSynthesisUtterance(result.answer);u.lang=language()==='en'?'en-US':'es-PE';speechSynthesis.speak(u)}}catch(e){setError((e as Error).message)}finally{setBusy(false);mode.current='text'}}
 return <section className="panel p-5"><h1 className="text-2xl font-bold">{t('Asistente por voz y texto')}</h1><p className="muted my-3">{t('Asistente de solo lectura. Las conversaciones no ejecutan escaneos ni modifican datos.')}</p><div aria-live="polite" className="my-4 grid gap-3">{messages.map((m,i)=><p className="whitespace-pre-wrap rounded-lg bg-slate-500/10 p-3" key={i}><b>{m.role==='user'?t('Tú'):t('Asistente')}: </b>{m.text}</p>)}</div><label className="block text-sm">{t('Mensaje')}<textarea className="input mt-2" maxLength={2000} value={draft} onChange={e=>{setDraft(e.target.value);mode.current='text'}}/></label><label className="my-3 flex gap-2 text-sm"><input type="checkbox" checked={voiceConsent} onChange={e=>setVoiceConsent(e.target.checked)}/>{t('Acepto usar dictado del navegador; el proveedor del navegador puede procesar audio.')}</label><label className="my-3 flex gap-2 text-sm"><input type="checkbox" checked={speak} onChange={e=>setSpeak(e.target.checked)}/>{t('Leer respuestas en voz alta')}</label><div className="flex gap-3"><button className="btn" disabled={busy||!draft.trim()} onClick={()=>void send()}>{busy?t('Procesando...'):t('Enviar')}</button><button className="btn" disabled={!voiceConsent||busy} onClick={record}>{listening?t('Detener'):t('Dictar')}</button><button className="btn" onClick={()=>speechSynthesis?.cancel()}>{t('Silenciar')}</button></div>{error&&<p role="alert" className="mt-3 text-red-500">{error}</p>}</section>
}
