import fs from 'node:fs';import ts from 'typescript';
const paths=['src/App.tsx','src/Automation.tsx','src/Chat.tsx'];const strings=new Set();
for(const path of paths){const file=ts.createSourceFile(path,fs.readFileSync(path,'utf8'),ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);function visit(n){if(ts.isJsxText(n)&&n.text.trim())strings.add(n.text.trim());if(ts.isStringLiteral(n)&&(/\s|[áéíóúñÁÉÍÓÚ]/.test(n.text)||/^[A-Z][a-z]+$/.test(n.text))&&!/[{}<>\/]|^className|^application|^http/.test(n.text)&&n.text.length<1300)strings.add(n.text);ts.forEachChild(n,visit)}visit(file)}
fs.writeFileSync('src/translations.source.json',JSON.stringify([...strings],null,2));console.log(strings.size);
