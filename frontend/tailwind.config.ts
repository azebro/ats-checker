import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/app/**/*.{ts,tsx}",
    "./src/components/**/*.{ts,tsx}",
    "./src/hooks/**/*.{ts,tsx}",
    "./src/lib/**/*.{ts,tsx}"
  ],
  theme: {
    extend: {
      colors: {
        canvas: "#f4f3ef",
        ink: "#151821",
        primary: {
          50: "#eef6ff",
          100: "#d9ebff",
          200: "#b8d9ff",
          300: "#8ac0ff",
          400: "#569efe",
          500: "#2e7bf0",
          600: "#1d63d0",
          700: "#194ea5",
          800: "#193f82",
          900: "#19376b"
        }
      },
      fontFamily: {
        sans: ["var(--font-sans)"],
        display: ["var(--font-display)"]
      },
      boxShadow: {
        panel: "0 18px 60px rgba(15, 23, 42, 0.08)",
        insetRing: "inset 0 1px 0 rgba(255, 255, 255, 0.6)"
      },
      backgroundImage: {
        grid: "linear-gradient(rgba(37, 99, 235, 0.08) 1px, transparent 1px), linear-gradient(90deg, rgba(37, 99, 235, 0.08) 1px, transparent 1px)"
      }
    }
  },
  plugins: []
};

export default config;