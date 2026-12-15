import { ImageResponse } from "next/og";

export const alt = "Aaron Ouyang";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpengraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          padding: "0 96px",
          background: "#000",
          color: "#f5f5f5",
        }}
      >
        <div style={{ fontSize: 112, fontFamily: "serif", lineHeight: 1 }}>Aaron Ouyang</div>
        <div style={{ fontSize: 36, marginTop: 32, color: "#9a9a9a" }}>
          software engineer · founder · 3D designer
        </div>
        <div style={{ fontSize: 28, marginTop: 64, color: "#6a6a6a" }}>aaronouyang.xyz</div>
      </div>
    ),
    size,
  );
}
