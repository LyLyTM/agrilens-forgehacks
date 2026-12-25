import React from 'react';
import {AbsoluteFill, Audio, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig, Easing} from 'remotion';
import scenesData from './scenes.json';
import timings from './timings.json';

type Scene = {kicker:string;title:string;body:string;image?:string;bullets?:string[];en:string;vi:string};
type Project = {name:string;tagline:string;accent:string;accent2:string;scenes:Scene[]};
const DATA = scenesData as unknown as Record<string,Project>;
const TIMES = timings as unknown as Record<string,number[]>;
export const FPS = 24;
export const totalFrames = (p:string)=>Math.ceil(TIMES[p].reduce((a,b)=>a+b,0)*FPS);

const SceneView:React.FC<{p:Project;s:Scene;lang:string;idx:number;dur:number;proj:string}> = ({p,s,lang,idx,dur,proj})=>{
  const frame=useCurrentFrame(); const {fps}=useVideoConfig();
  const enter=spring({frame,fps,config:{damping:200},durationInFrames:24});
  const exit=interpolate(frame,[dur*FPS-14,dur*FPS-1],[1,0],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
  const imgScale=interpolate(frame,[0,dur*FPS],[1.06,1.0],{easing:Easing.out(Easing.quad)});
  const sub = proj==='campusdoc' ? s.en : (lang==='vi'?s.vi:s.en);
  const hasImg=!!s.image;
  return <AbsoluteFill style={{opacity:exit,fontFamily:'Inter, "Noto Sans", Arial, sans-serif',color:'#f8fafc'}}>
    <div style={{position:'absolute',inset:0,background:`radial-gradient(1100px 700px at ${idx%2?82:16}% 12%, ${p.accent}55, transparent 60%),radial-gradient(900px 650px at ${idx%2?12:88}% 92%, ${p.accent2}44, transparent 60%),linear-gradient(135deg,#070b16,#0b1224 55%,#0a1628)`}}/>
    <div style={{position:'absolute',inset:0,opacity:.16,backgroundImage:'linear-gradient(#ffffff22 1px,transparent 1px),linear-gradient(90deg,#ffffff22 1px,transparent 1px)',backgroundSize:'96px 96px',transform:`translateY(${frame*0.25%96}px)`}}/>
    <div style={{position:'absolute',top:54,left:76,right:76,display:'flex',justifyContent:'space-between',alignItems:'center'}}>
      <div style={{display:'flex',gap:16,alignItems:'center'}}><div style={{width:52,height:52,borderRadius:16,background:`linear-gradient(135deg,${p.accent},${p.accent2})`,display:'grid',placeItems:'center',fontSize:28,fontWeight:900}}>{p.name[0]}</div>
      <div><div style={{fontSize:30,fontWeight:850,letterSpacing:.2}}>{p.name}</div><div style={{fontSize:19,color:'#aebbd2'}}>{p.tagline}</div></div></div>
      <div style={{fontSize:20,color:'#aebbd2',border:'1px solid #ffffff33',padding:'10px 18px',borderRadius:999}}>{String(idx+1).padStart(2,'0')} / {String(p.scenes.length).padStart(2,'0')}</div>
    </div>
    <div style={{position:'absolute',left:76,right:76,top:168,bottom:190,display:'flex',gap:56,alignItems:'center'}}>
      <div style={{flex:hasImg?'0 0 42%':'1',transform:`translateY(${(1-enter)*46}px)`,opacity:enter}}>
        <div style={{display:'inline-block',fontSize:21,fontWeight:850,letterSpacing:3,color:p.accent,border:`1px solid ${p.accent}88`,background:'#ffffff10',padding:'10px 16px',borderRadius:999,marginBottom:28}}>{s.kicker}</div>
        <div style={{fontSize:hasImg?72:96,lineHeight:1.02,fontWeight:900,letterSpacing:-2.5,maxWidth:1200}}>{s.title}</div>
        <div style={{fontSize:hasImg?30:36,lineHeight:1.42,color:'#cbd5e1',marginTop:28,maxWidth:1050}}>{s.body}</div>
        {s.bullets&&<div style={{display:'flex',flexWrap:'wrap',gap:14,marginTop:34}}>{s.bullets.map((b,i)=>{
          const o=interpolate(frame,[18+i*10,34+i*10],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
          return <div key={b} style={{opacity:o,transform:`translateY(${(1-o)*18}px)`,fontSize:25,fontWeight:750,background:'#ffffff14',border:'1px solid #ffffff2a',padding:'14px 20px',borderRadius:18}}>✓ {b}</div>})}</div>}
      </div>
      {hasImg&&<div style={{flex:1,transform:`translateY(${(1-enter)*60}px) rotate(${(1-enter)*1.2}deg)`,opacity:enter}}>
        <div style={{borderRadius:34,padding:12,background:'linear-gradient(145deg,#ffffff2e,#ffffff08)',border:'1px solid #ffffff33',boxShadow:'0 42px 110px #000a'}}>
          <div style={{borderRadius:24,overflow:'hidden',aspectRatio:'16/9',background:'#0f172a'}}><Img src={staticFile(s.image!.slice(1))} style={{width:'100%',height:'100%',objectFit:'cover',transform:`scale(${imgScale})`}}/></div>
        </div>
        <div style={{textAlign:'center',fontSize:19,color:'#94a3b8',marginTop:16}}>Real product UI · {p.name}</div>
      </div>}
    </div>
    <div style={{position:'absolute',left:220,right:220,bottom:52,textAlign:'center'}}>
      <span style={{display:'inline-block',fontSize:31,lineHeight:1.35,fontWeight:650,background:'#020617cc',border:'1px solid #ffffff26',borderRadius:18,padding:'14px 24px'}}>{sub}</span>
    </div>
  </AbsoluteFill>;
};

export const DemoVideo:React.FC<{project:string;lang:string}> = ({project,lang})=>{
  const p=DATA[project]; const times=TIMES[project]; let from=0;
  const frame=useCurrentFrame(); const total=totalFrames(project);
  return <AbsoluteFill style={{background:'#070b16'}}>
    <Audio src={staticFile('music.wav')} volume={0.55}/>
    {p.scenes.map((s,i)=>{const dur=times[i];const start=from;from+=Math.round(dur*FPS);
      return <Sequence key={i} from={start} durationInFrames={Math.round(dur*FPS)}>
        <Audio src={staticFile(`audio/${project}-${String(i).padStart(2,'0')}-${lang}.mp3`)} volume={1}/>
        <SceneView p={p} s={s} lang={lang} idx={i} dur={dur} proj={project}/>
      </Sequence>})}
    <div style={{position:'absolute',left:0,bottom:0,height:7,width:`${frame/total*100}%`,background:`linear-gradient(90deg,${p.accent},${p.accent2})`}}/>
  </AbsoluteFill>;
};
