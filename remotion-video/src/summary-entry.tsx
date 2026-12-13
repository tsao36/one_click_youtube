import React from 'react';
import {AbsoluteFill, Audio, Composition, Img, OffthreadVideo, Sequence, staticFile, registerRoot} from 'remotion';

type Scene = {title:string; narration:string; kind:string; frames:number; start:number; credit:string;
  framing:'contain'|'cover'; steps:string[]; picture?:string; audio?:string;
  captions?:{start:number; frames:number; text:string}[]};
type Props = {scenes:Scene[]; frames:number; music:string; gain:number};
function Summary({scenes,music,gain}:Props) {
  let cursor=0;
  return <AbsoluteFill style={{background:'#101418',color:'#fff',fontFamily:'Microsoft JhengHei, sans-serif'}}>
    {scenes.map((scene,index)=>{
      const from=cursor;
      cursor+=scene.frames;
      const photo=scene.kind==='photo';
      const media:React.CSSProperties={width:'100%',height:'100%',objectFit:scene.framing};
      return <Sequence key={index} from={from} durationInFrames={scene.frames}>
        {music && <Audio src={staticFile(music)} startFrom={from} volume={gain*(scene.audio || scene.kind==='interview' ? .55 : 1)}/>}
        {photo && scene.picture && <div style={{position:'absolute',left:390,right:36,top:50,bottom:145}}>
          <Img src={staticFile(scene.picture)} style={media}/>
        </div>}
        {!photo && scene.picture && <OffthreadVideo src={staticFile(scene.picture)} style={media}
          muted={scene.kind!=='interview'}/>}
        {scene.audio && <Audio src={staticFile(scene.audio)}/>}
        <div style={{position:'absolute',left:40,top:42,maxWidth:photo?310:850,background:'#101418df',
          padding:'12px 18px',fontWeight:800,fontSize:photo?39:31,color:'#ffd044'}}>{scene.title}</div>
        {scene.kind==='diagram' && <div style={{position:'absolute',inset:'160px 75px 155px',
          display:'flex',flexWrap:'wrap',alignItems:'center',justifyContent:'center',gap:24}}>
          {scene.steps.map((step,i)=><div key={i} style={{border:'2px solid #ffd044',
            padding:'20px 25px',fontSize:31,maxWidth:320}}>{step}</div>)}
        </div>}
        {scene.credit && <div style={{position:'absolute',left:42,bottom:105,background:'#101418eb',
          padding:8,fontSize:18}}>{scene.credit}</div>}
        {scene.captions?.map((cue,i)=><Sequence key={i} from={cue.start} durationInFrames={cue.frames} layout="none">
          <div style={{position:'absolute',left:35,right:35,bottom:35,textAlign:'center',fontSize:29}}>
            <span style={{background:'#000e',padding:'4px 12px'}}>{cue.text}</span>
          </div>
        </Sequence>)}
      </Sequence>;
    })}
  </AbsoluteFill>;
}
registerRoot(()=> <Composition id="VideoSummaryStudio" component={Summary} fps={24} width={1280}
  height={720} durationInFrames={1} defaultProps={{scenes:[],frames:1,music:'',gain:0}}
  calculateMetadata={({props})=>({durationInFrames:props.frames})}/>);

