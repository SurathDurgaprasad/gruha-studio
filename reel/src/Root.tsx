import React from "react";
import { Composition } from "remotion";
import { PropertyReel, calculateReelMetadata } from "./PropertyReel";
import { ReelSchema, type ReelProps } from "./schema";
import sample from "./sample-props.json";

// Real props come from the Python generator via `--props=<file>`; sample-props.json
// is only the Studio preview default (generated from samples/aranya-heights-3bhk.yaml).
export const RemotionRoot: React.FC = () => (
  <Composition
    id="PropertyReel"
    component={PropertyReel}
    schema={ReelSchema}
    defaultProps={sample as ReelProps}
    calculateMetadata={calculateReelMetadata}
    durationInFrames={660}
    fps={30}
    width={1080}
    height={1920}
  />
);
