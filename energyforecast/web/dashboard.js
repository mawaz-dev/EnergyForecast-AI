"use strict";
const $ = id => document.getElementById(id);
const run = $("run"), method = $("method"), status = $("status");
let offset = 0, total = 0, pageSize = 100, summary = null, records = [], version = 0;
const fmt = value => value == null ? "—" : Number(value).toLocaleString(undefined, {maximumFractionDigits: 2});
async function json(url) {
  const response = await fetch(url, {cache: "no-store"});
  if (!response.ok) throw new Error("Request failed (" + response.status + ")");
  return response.json();
}
function options(select, data) {
  select.replaceChildren();
  for (const [value, label] of data) select.add(new Option(label, value));
  select.disabled = !data.length;
}
function metric(label, value, unit) {
  const div = document.createElement("div"), name = document.createElement("span"), number = document.createElement("strong");
  div.className = "metric"; name.textContent = label; number.textContent = fmt(value) + (value == null ? "" : " " + unit);
  div.append(name, number); return div;
}
function showMetrics() {
  const interval = summary.kind === "interval";
  const score = interval ? summary.overall.point_metrics : summary.methods[method.value];
  const values = [["MAE", score.mae_wh, "Wh"], ["RMSE", score.rmse_wh, "Wh"], ["Bias", score.bias_wh, "Wh"],
    ["WAPE", score.wape_percent, "%"]];
  if (interval) values.push(["Observed coverage", summary.overall.coverage_percent, "%"], ["Mean width", summary.overall.mean_width_wh,"Wh"]);
  $("metrics").replaceChildren(...values.map(item => metric(...item)));
  $("meta").textContent = summary.provenance.replaceAll("_"," ") + " · " + summary.horizon_hours + "h forecast horizon · " + score.observations + " scored hours · Dataset " + summary.dataset_sha256.slice(0,12);
}
function plot() {
  const canvas = $("chart"), rect = canvas.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
  canvas.width = Math.max(1, Math.round(rect.width*dpr)); canvas.height = Math.max(1, Math.round(rect.height*dpr));
  const ctx = canvas.getContext("2d"); ctx.scale(dpr,dpr);
  if (!records.length || !rect.width) return;
  const w=rect.width,h=rect.height,left=58,right=w-10,top=16,bottom=h-28;
  const upper = Math.max(1,...records.flatMap(r => [r.actual_energy_wh,r.predicted_energy_wh,r.upper_wh || 0]));
  const x=i=>left+(right-left)*(records.length===1?.5:i/(records.length-1));
  const y=v=>bottom-(bottom-top)*v/upper;
  ctx.font="11px system-ui"; ctx.fillStyle="#a5b6c9"; ctx.strokeStyle="#2a394c";
  for(let i=0;i<=4;i++){const value=upper*i/4, yy=y(value); ctx.beginPath();ctx.moveTo(left,yy);ctx.lineTo(right,yy);ctx.stroke();ctx.fillText(fmt(value),2,yy+4);}
  ctx.fillText("Wh",2,10);
  if(records[0].lower_wh!==undefined){
    ctx.beginPath(); records.forEach((r,i)=>i?ctx.lineTo(x(i),y(r.upper_wh)):ctx.moveTo(x(i),y(r.upper_wh)));
    for(let i=records.length-1;i>=0;i--)ctx.lineTo(x(i),y(records[i].lower_wh));
    ctx.closePath();ctx.fillStyle="rgba(186,172,235,.22)";ctx.fill();
  }
  for(const [key,color] of [["actual_energy_wh","#5ce3bf"],["predicted_energy_wh","#77aaff"]]){
    ctx.strokeStyle=color;ctx.fillStyle=color;ctx.lineWidth=2;ctx.beginPath();
    records.forEach((r,i)=>i?ctx.lineTo(x(i),y(r[key])):ctx.moveTo(x(i),y(r[key])));ctx.stroke();
    if(records.length===1){ctx.beginPath();ctx.arc(x(0),y(records[0][key]),3,0,Math.PI*2);ctx.fill();}
  }
  ctx.fillStyle="#a5b6c9";ctx.fillText(records[0].timestamp_utc.slice(5,16).replace("T"," "),left,h-5);
  const end=records.at(-1).timestamp_utc.slice(5,16).replace("T"," ");ctx.fillText(end,Math.max(left,right-ctx.measureText(end).width),h-5);
}
async function loadSeries() {
  const token=++version, id=run.value, selected=method.value;
  $("prev").disabled=$("next").disabled=true; status.textContent="Loading prediction evidence…";
  try{
    const query=new URLSearchParams({limit:String(pageSize),offset:String(offset)});
    if(summary.kind==="backtest")query.set("method",selected);
    const data=await json("/api/runs/"+encodeURIComponent(id)+"/series?"+query);
    if(token!==version)return;
    total=data.total;records=data.records;showMetrics();$("results").hidden=false;
    $("range").textContent=records.length?records[0].timestamp_utc+" to "+records.at(-1).timestamp_utc:"No records";
    $("interval-key").hidden=summary.kind!=="interval";
    $("page").textContent=(total?offset+1:0)+"–"+Math.min(offset+pageSize,total)+" of "+total;
    $("prev").disabled=offset===0;$("next").disabled=offset+pageSize>=total;
    $("rows").replaceChildren(...records.map(r=>{
      const tr=document.createElement("tr");
      for(const item of [r.timestamp_utc,r.lead_hours,fmt(r.actual_energy_wh),fmt(r.predicted_energy_wh),fmt(r.predicted_energy_wh-r.actual_energy_wh),r.lower_wh===undefined?"—":fmt(r.lower_wh)+" – "+fmt(r.upper_wh)]){
        const td=document.createElement("td");td.textContent=item;tr.append(td);
      }return tr;
    }));
    status.textContent=""; plot();
  }catch(e){if(token===version){status.textContent=e.message;$("results").hidden=true;}}
}
async function selectRun(){
  const token=++version; $("results").hidden=true;method.disabled=true;offset=0;
  if(!run.value)return;
  try{
    status.textContent="Loading experiment…";
    const result=await json("/api/runs/"+encodeURIComponent(run.value));
    if(token!==version)return;summary=result;
    options(method,result.kind==="backtest"?result.rank_by_mae.map(m=>[m,m.replaceAll("_"," ")]):[["ridge_weekly","Ridge weekly (fixed)"]]);
    method.disabled=result.kind==="interval";await loadSeries();
  }catch(e){if(token===version)status.textContent=e.message;}
}
async function refresh(){
  const token=++version; $("results").hidden=true;run.disabled=true;method.disabled=true;
  try{
    status.textContent="Loading experiments…";const data=await json("/api/runs?limit=100");
    if(token!==version)return;
    options(run,data.runs.map(r=>[r.id,r.kind+" · "+r.id.slice(0,12)+" · "+r.provenance.replaceAll("_"," ")]));
    if(!data.runs.length){status.textContent="No experiments saved. Run the record command first.";return;}
    await selectRun();
  }catch(e){if(token===version)status.textContent=e.message;}
}
run.addEventListener("change",selectRun);method.addEventListener("change",()=>{offset=0;loadSeries();});
$("reload").addEventListener("click",refresh);$("prev").addEventListener("click",()=>{offset=Math.max(0,offset-pageSize);loadSeries();});
$("next").addEventListener("click",()=>{if(offset+pageSize<total){offset+=pageSize;loadSeries();}});
window.addEventListener("resize",()=>{if(!$("results").hidden)plot();});refresh();
