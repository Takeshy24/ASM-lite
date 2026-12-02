import translations from './translations.json';
export function language(){return localStorage.getItem('asm_language')==='en'?'en':'es'}
export function t(value:string){return language()==='en'?(translations as Record<string,string>)[value]||value:value}
export function setLanguage(value:string){localStorage.setItem('asm_language',value);window.location.reload()}
export function LanguageSwitch(){return null}
