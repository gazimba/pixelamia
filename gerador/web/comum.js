// O que as duas telas usam.
const $=s=>document.querySelector(s);
let tempoRecado,feitas=-1;
async function api(rota,corpo){
  let r;
  try{r=await fetch('/api/'+rota,corpo===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(corpo)})}
  catch{throw Error('O programa foi fechado. Abra de novo pelo arquivo "Abrir".')}
  const j=await r.json().catch(()=>({}));
  if(!r.ok)throw Error(typeof j.detail==='string'?j.detail:'Confira os campos e tente de novo.');
  return j}
function recado(t,desfazer){const e=$('#recado'),b=e.querySelector('button');(document.querySelector('dialog[open]')||document.body).append(e);e.querySelector('span').textContent=t;b.hidden=!desfazer;b.onclick=()=>{e.style.display='none';desfazer()};e.style.display='flex';clearTimeout(tempoRecado);tempoRecado=setTimeout(()=>e.style.display='none',desfazer?8000:4000)}
const tentar=f=>async(...a)=>{try{await f(...a)}catch(e){recado(e.message)}};
const el=(t,p={},...f)=>{const e=Object.assign(document.createElement(t),p);e.append(...f);return e};
const marcar=(b,s)=>b.setAttribute('aria-pressed',!!s);
const lerArquivo=f=>new Promise((ok,no)=>{if(f.size>2e7)return no(Error('Essa imagem é grande demais. Use uma de até 20 MB.'));const l=new FileReader;l.onload=()=>ok(l.result);l.onerror=()=>no(Error('Não consegui ler esse arquivo.'));l.readAsDataURL(f)});
// Barra do motor e andamento. Usa proj e carregar() de cada tela.
async function olhar(){
  try{const s=await api('estado'),t=s.trabalho,m=$('#motor');m.className='motor '+s.motor;
    m.querySelector('span').textContent={ligado:'Motor ligado',ligando:'Abrindo o motor…',desligado:'Motor desligado'}[s.motor];
    $('#desligar').hidden=s.motor!=='ligado'||!!t||s.na_fila>0;
    $('#aviso').style.display=s.erro?'block':'none';$('#aviso').textContent=s.erro||'';
    $('#andamento').style.display=t||s.na_fila?'flex':'none';
    if(t){const mais=s.na_fila?` Mais ${s.na_fila} na fila.`:'',n=`${Math.min(t.feitas+1,t.total)} de ${t.total}`;
      $('#andamento p').textContent=(s.cancelando?'Cancelando depois '+(t.filme?'deste movimento…':'desta imagem…'):s.motor==='ligando'?'Abrindo o motor de imagem. Pode levar um minuto.':t.filme?`Animando a direção ${n}. ${t.texto}`:`Desenhando ${n}: ${t.texto}`)+mais;
      const p=$('#andamento progress');if(s.motor==='ligando')p.removeAttribute('value');else p.value=t.feitas/t.total}
    const n=t?t.inicio+':'+t.feitas:0;if(n!==feitas){feitas=n;if(proj)await carregar()}
  }catch(e){$('#aviso').style.display='block';$('#aviso').textContent=e.message;$('#andamento').style.display='none'}
  setTimeout(olhar,1000)}
$('#cancelar').onclick=tentar(()=>api('cancelar',{}));$('#desligar').onclick=tentar(()=>api('desligar',{}));
