import React from "react";
import { AbsoluteFill, CalculateMetadataFunction, Series } from "remotion";
import { Scene } from "./Scene";
import type { ReelProps } from "./schema";

export const calculateReelMetadata: CalculateMetadataFunction<ReelProps> = ({ props }) => ({
  durationInFrames: props.scenes.reduce((a, s) => a + s.durationInFrames, 0),
  fps: props.fps,
  width: props.width,
  height: props.height,
});

export const PropertyReel: React.FC<ReelProps> = (props) => (
  <AbsoluteFill style={{ backgroundColor: "#1d3b3f" }}>
    <Series>
      {props.scenes.map((s, i) => (
        <Series.Sequence key={s.id} name={s.id} durationInFrames={s.durationInFrames}>
          <Scene scene={s} disclosure={props.disclosure} index={i} />
        </Series.Sequence>
      ))}
    </Series>
  </AbsoluteFill>
);
