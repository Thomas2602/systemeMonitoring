import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#0B0F14",
        surface: "#131922",
        border: "#232B36",
        text: "#E6EAEF",
        muted: "#7C8798",
        mains: "#34D399",
        battery: "#F5A623",
        critical: "#F0524D",
      },
      fontFamily: {
        display: ["var(--font-display)"],
        body: ["var(--font-body)"],
        mono: ["var(--font-mono)"],
      },
      keyframes: {
        flow: {
          "0%": { strokeDashoffset: "24" },
          "100%": { strokeDashoffset: "0" },
        },
        "pulse-fast": {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.35" },
        },
      },
      animation: {
        flow: "flow 1s linear infinite",
        "flow-slow": "flow 2.2s linear infinite",
        "pulse-fast": "pulse-fast 0.9s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

export default config;
