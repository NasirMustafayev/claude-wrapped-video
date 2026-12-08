import React from 'react';
import {Composition} from 'remotion';
import {Reel} from './Reel';
import {DURATION} from './data';

export const Root: React.FC = () => (
  <Composition id="Wrapped" component={Reel} durationInFrames={Math.round(DURATION * 30)} fps={30} width={1080} height={1920} />
);
