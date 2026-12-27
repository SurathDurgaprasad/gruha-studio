import React from "react";
import {
  AbsoluteFill,
  Easing,
  Img,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type { SceneProps } from "./schema";

const INK = "#1d3b3f";
const MARIGOLD = "#d59a1e";
const PAPER = "#fbfcfa";
const DISPLAY = "Bahnschrift, 'DIN Alternate', 'Arial Narrow', sans-serif";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

export const Scene: React.FC<{ scene: SceneProps; disclosure: string; index: number }> = ({
  scene,
  disclosure,
  index,
}) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const drift = index % 2 === 0 ? 1 : -1;
  const headSize = scene.headline.length < 16 ? 104 : 84;

  return (
    <AbsoluteFill style={{ backgroundColor: INK, overflow: "hidden" }}>
      {/* Ken Burns: slow zoom + horizontal drift */}
      <Img
        src={staticFile(scene.image)}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          scale: interpolate(frame, [0, durationInFrames], [scene.zoomFrom, scene.zoomTo], clamp),
          translate: interpolate(frame, [0, durationInFrames], ["0px 0px", `${drift * 40}px 0px`], clamp),
          opacity: interpolate(frame, [0, 9], [0, 1], clamp),
        }}
      />
      <AbsoluteFill
        style={{ background: "linear-gradient(180deg, rgba(18,36,38,0) 45%, rgba(18,36,38,0.82) 100%)" }}
      />
      <AbsoluteFill
        style={{
          justifyContent: "flex-end",
          padding: "0 90px 260px",
          fontFamily: DISPLAY,
          color: PAPER,
          opacity: interpolate(frame, [10, 24], [0, 1], clamp),
          translate: interpolate(frame, [10, 28], ["0px 60px", "0px 0px"], {
            ...clamp,
            easing: Easing.bezier(0.16, 1, 0.3, 1),
          }),
        }}
      >
        <div
          style={{
            width: interpolate(frame, [14, 34], [0, 120], clamp),
            height: 10,
            background: MARIGOLD,
            marginBottom: 26,
          }}
        />
        <div style={{ fontSize: 46, color: MARIGOLD, fontWeight: 600, marginBottom: 18 }}>{scene.kicker}</div>
        <div style={{ fontSize: headSize, fontWeight: 700, lineHeight: 1.05 }}>{scene.headline}</div>
        {scene.sub ? <div style={{ fontSize: 52, marginTop: 22, color: "#e8ece7" }}>{scene.sub}</div> : null}
        {scene.items.map((it, i) => (
          <div
            key={it}
            style={{
              fontSize: 46,
              marginTop: 20,
              display: "flex",
              alignItems: "center",
              gap: 22,
              opacity: interpolate(frame, [26 + i * 8, 38 + i * 8], [0, 1], clamp),
            }}
          >
            <span style={{ width: 16, height: 16, background: MARIGOLD, display: "inline-block" }} />
            {it}
          </div>
        ))}
      </AbsoluteFill>
      {scene.kind === "cta" ? (
        <AbsoluteFill style={{ justifyContent: "flex-end", padding: "0 90px 80px" }}>
          <div style={{ fontFamily: DISPLAY, fontSize: 30, lineHeight: 1.3, color: "#e8ece7" }}>{disclosure}</div>
        </AbsoluteFill>
      ) : null}
    </AbsoluteFill>
  );
};
