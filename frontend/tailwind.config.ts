import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: "#090909",
        surface: "#111111",
        border: "#1a1a1a",
        muted: "#2a2a2a",
        dim: "#555555",
        text: "#f0f0f0",
        sub: "#888888",
        green: "#00FF85",
        red: "#FF3B5C",
        yellow: "#FFB800",
        blue: "#3B82F6",
      },
      fontFamily: {
        mono: ["JetBrains Mono", "Fira Mono", "monospace"],
        sans: ["Inter", "system-ui", "sans-serif"],
      },
      animation: {
        "pulse-green": "pulse-green 2s ease-in-out infinite",
        "fade-in": "fade-in 0.3s ease",
        "slide-up": "slide-up 0.4s ease",
        "number-tick": "number-tick 0.2s ease",
      },
      keyframes: {
        "pulse-green": {
          "0%, 100%": { boxShadow: "0 0 0 0 rgba(0,255,133,0)" },
          "50%": { boxShadow: "0 0 12px 2px rgba(0,255,133,0.3)" },
        },
        "fade-in": {
          from: { opacity: "0" },
          to: { opacity: "1" },
        },
        "slide-up": {
          from: { opacity: "0", transform: "translateY(8px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        "number-tick": {
          from: { transform: "translateY(-4px)", opacity: "0.5" },
          to: { transform: "translateY(0)", opacity: "1" },
        },
      },
    },
  },
  plugins: [],
};
export default config;
