(function(){
var cfg=window.__alphaAnalyticsConfig||{};
var ga4=(cfg.ga4||"").toString().trim();
var ymId=(cfg.ym||"").toString().trim();
var ymOptions=cfg.ymOptions||{};
function loadScript(src,cb){
try{
var s=document.createElement("script");
s.async=true;
s.src=src;
s.onload=function(){if(typeof cb==="function")cb(true);};
s.onerror=function(){if(typeof cb==="function")cb(false);};
var h=document.head||document.getElementsByTagName("head")[0]||document.documentElement;
h.appendChild(s);
return true;
}catch(e){
if(typeof cb==="function")cb(false);
return false;
}
}
function ensureGtag(){
if(typeof window.gtag==="function")return;
window.dataLayer=window.dataLayer||[];
window.gtag=function(){window.dataLayer.push(arguments);};
}
function initGa(){
if(!ga4)return;
ensureGtag();
try{window.gtag("js",new Date());}catch(e){}
try{window.gtag("config",ga4);}catch(e){}
loadScript("https://www.googletagmanager.com/gtag/js?id="+encodeURIComponent(ga4),function(){});
}
function ensureYmQueue(){
if(typeof window.ym==="function"&&window.ym.a)return;
var f=function(){(f.a=f.a||[]).push(arguments);};
f.a=f.a||[];
window.ym=window.ym||f;
}
function initYm(){
if(!ymId)return;
ensureYmQueue();
loadScript("https://mc.yandex.ru/metrika/tag.js",function(){});
try{
var id=parseInt(ymId,10);
if(!isNaN(id))window.ym(id,"init",ymOptions||{});
}catch(e){}
}
function gtagEvent(name,params){
try{
if(typeof window.gtag==="function")window.gtag("event",name,params||{});
}catch(e){}
}
function ymGoal(name,params){
try{
var id=parseInt(ymId,10);
if(!id||typeof window.ym!=="function")return;
window.ym(id,"reachGoal",name,params||{});
}catch(e){}
}
window.alphaAnalytics=window.alphaAnalytics||{};
window.alphaAnalytics.event=function(name,params){
if(!name)return;
gtagEvent(name,params);
};
window.alphaAnalytics.goal=function(name,params){
if(!name)return;
ymGoal(name,params);
};
window.alphaAnalytics.lead=function(formName,params){
var p=params&&typeof params==="object"?params:{};
p.form_name=formName||"";
gtagEvent("generate_lead",p);
ymGoal("lead_submit",p);
};
window.alphaAnalytics.click=function(kind,value,params){
var p=params&&typeof params==="object"?params:{};
p.kind=kind||"";
if(value!=null)p.value=value;
gtagEvent("click",p);
ymGoal(kind||"click",p);
};
if(ga4)initGa();
if(ymId)initYm();
})();
