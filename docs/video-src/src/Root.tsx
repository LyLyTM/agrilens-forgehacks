import React from 'react';
import {Composition} from 'remotion';
import {DemoVideo,totalFrames,FPS} from './Video';
export const Root:React.FC=()=> <>{['creditclock','agrilens','campusdoc'].flatMap(p=>['en','vi'].map(lang=>
 <Composition key={p+lang} id={`${p}-${lang}`} component={DemoVideo} durationInFrames={totalFrames(p)} fps={FPS} width={1920} height={1080} defaultProps={{project:p,lang}}/>))}</>;
