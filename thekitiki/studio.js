'use strict';
const $ = s=>document.querySelector(s), all = s=>[...document.querySelectorAll(s)];
const base='media/', cmd=$('#command'), video=$('video'), voice=$('audio');
const reduce=matchMedia('(prefers-reduced-motion: reduce)');
let timer;
function notify(text){
  clearTimeout(timer);
  $('.status').textContent=text;
  timer=setTimeout(()=>$('.status').textContent='',3500);
}
async function copy(el,button,suffix=''){
  const text=el.id==='address'?location.href:el.textContent+suffix;
  try{await navigator.clipboard.writeText(text)}
  catch{
    const range=document.createRange(), sel=getSelection();
    const temp=document.createElement('pre');
    if(suffix||el.id==='address'){
      temp.className='transfer';temp.textContent=text;document.body.append(temp);
    }
    range.selectNodeContents(temp.isConnected?temp:el);sel.removeAllRanges();sel.addRange(range);
    let done=false;
    try{done=document.execCommand('copy')}catch{}
    temp.remove();
    if(!done){range.selectNodeContents(el);sel.removeAllRanges();sel.addRange(range);notify('Press and hold the selected text, then choose Copy.');return}
    sel.removeAllRanges();
  }
  const label=button.querySelector('span');
  if(label){
    label.textContent='Copied';
    clearTimeout(button.restore);
    button.restore=setTimeout(()=>label.textContent=el===cmd?'Copy prompt':'',2300);
  }
  notify(suffix?'Prompt and link copied. Send them to your computer.':el===cmd?'Prompt copied. Paste it into your agent.':'Copied to clipboard.');
}
$('#address').onclick=function(){copy(this,this)};
all('[data-copy]').forEach(b=>b.onclick=()=>copy($('#'+b.dataset.copy),b));
$('.share').onclick=async function(){
  if(navigator.share){
    try{await navigator.share({text:cmd.textContent,url:location.href});return}
    catch(e){if(e.name==='AbortError')return}
  }
  await copy(cmd,this,'\n'+location.href);
};
function tabs(selector,panels,update){
  const list=all(selector+' button');
  function select(i,focus=false){
    list.forEach((b,n)=>{
      const active=n===i,panel=panels[n]||panels[0];
      b.id=panel.id+'-tab-'+n;
      b.setAttribute('aria-selected',active);
      b.setAttribute('aria-controls',panel.id);b.tabIndex=active?0:-1;
      if(panels.length>1)panel.hidden=!active;
      if(active)panel.setAttribute('aria-labelledby',b.id);
      if(focus&&active)b.focus();
    });
    if(update)update(i,list);
  }
  list.forEach((b,i)=>{
    b.onclick=()=>select(i);
    b.onkeydown=e=>{
      const next={ArrowRight:(i+1)%list.length,ArrowLeft:(i+list.length-1)%list.length,Home:0,End:list.length-1}[e.key];
      if(next!==undefined){e.preventDefault();select(next,true)}
    };
  });
  select(0);return select;
}
tabs('.tabs',[cmd],(i,list)=>{
  const dir=list[i].dataset.place;
  const parts=cmd.dataset.text.replace('. Check',dir?' in ./'+dir.slice(0,-1)+'. Check':'. Check').split('the local skills/ folder');
  const strong=document.createElement('strong');strong.textContent='the local skills/ folder';
  cmd.replaceChildren(parts[0],strong,parts[1]);
});
tabs('.switch',[$('#first'),$('#dev')]);
tabs('.steps',all('.stage'),(i,list)=>{
  voice.pause();
  const next=list[(i+1)%list.length];
  $('.advance span').textContent='0'+(i+1)+' / 05';
  $('.advance button').firstChild.textContent=(i===4?'Back to ':'Next · ')+next.textContent+' ';
  $('.advance button').onclick=()=>{next.click();next.focus({preventScroll:true});$('.steps').scrollIntoView({block:'start'})};
});
const films=[
 ['crane','Tower crane','A crane turns above a city under construction'],
 ['temple','Temple steps','A crowd climbing steps towards a temple'],
 ['house','House lift','Workers lifting the walls of a house on jacks']
];
let index=0,visible=false,wantsPlay=!reduce.matches&&!navigator.connection?.saveData;
function state(media,button,title){
  const refresh=()=>{
    const stopped=media.paused||media.ended;
    button.setAttribute('aria-label',(stopped?'Play ':'Pause ')+title);
    button.querySelector('path').setAttribute('d',stopped?'M6 3v18l14-9Z':'M5 4h5v16H5zM14 4h5v16h-5z');
  };
  ['play','pause','ended','error'].forEach(e=>media.addEventListener(e,refresh));
}
state(video,$('#play'),'film');state(voice,$('#listen'),'narration');
function run(){
  if(!visible||!wantsPlay||document.hidden){video.pause();return}
  if(!video.getAttribute('src'))video.src=base+films[index][0]+'.mp4';
  video.muted=true;
  video.play().catch(e=>{if(e.name!=='AbortError')wantsPlay=false});
}
function show(n){
  index=(n+films.length)%films.length;
  const [id,label,alt]=films[index];
  video.pause();video.removeAttribute('src');video.poster=base+id+'.webp';video.load();
  video.setAttribute('aria-label',alt);
  const board=$('#display');board.setAttribute('aria-label',label);
  board.replaceChildren(...[...label].map(c=>{const flap=document.createElement('span');flap.textContent=c;flap.ariaHidden='true';return flap}));
  run();
}
show(0);
new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;run()}).observe(video);
document.addEventListener('visibilitychange',()=>{if(document.hidden)voice.pause();run()});
reduce.onchange=()=>{wantsPlay=!reduce.matches;run()};
$('#prev').onclick=()=>show(index-1);
$('#next').onclick=()=>show(index+1);
$('#play').onclick=()=>{wantsPlay=video.paused;run()};
const words=all('.words button');
function sync(){
  const t=voice.currentTime+45.375;
  $('.transport output').textContent=t.toFixed(2);
  $('.wave').style.setProperty('--pct',100*voice.currentTime/4.25+'%');
  words.forEach((b,i)=>b.classList.toggle('on',t>=+b.dataset.second&&t<(+words[i+1]?.dataset.second||49.49)));
  const groups=[[45.41,'Now the bolts'],[46.50,'come out,'],[47.28,'and the jack'],[48.00,'pushes the whole'],[48.95,'head up.']];
  const text=groups.reduce((s,g)=>t>=g[0]?g[1]:s,groups[0][1]);
  if($('.subtitle span').textContent!==text)$('.subtitle span').textContent=text;
  if(!voice.paused)requestAnimationFrame(sync);
}
voice.onplay=sync;voice.onended=sync;voice.onseeked=()=>{if(voice.paused)sync()};
function speak(){voice.play().catch(()=>notify('Could not play. Try again in your browser.'))}
$('#listen').onclick=()=>voice.paused?speak():voice.pause();
words.forEach(b=>b.onclick=()=>{const seek=()=>voice.currentTime=b.dataset.second-45.375;
  if(voice.readyState)seek();else voice.onloadedmetadata=()=>{seek();voice.onloadedmetadata=null};
  speak()});
$('.compare input').oninput=e=>$('.compare').style.setProperty('--pos',e.target.value+'%');
all('.cuts button').forEach(b=>b.onclick=()=>{
  all('.cuts button').forEach(x=>x.setAttribute('aria-pressed',x===b));
  $('.cuts img').src=base+'s'+b.dataset.shot+'.webp';
  $('.cuts img').alt=b.lastChild.textContent;
});
let end=false;
$('#change').onclick=function(){
  end=!end;
  $('.cover img').src=base+(end?'s20':'s01')+'.webp';
  $('.cover img').alt=end?'The small orange crane in pieces inside a lift':'The crane above the street';
  $('.cover blockquote').textContent=end?'“And the last one goes home in the elevator.”':'“Who put that crane all the way up there?”';
  this.textContent=end?'Try the opening':'Try the ending';
};

/* The Kitiki page, 29 December */
