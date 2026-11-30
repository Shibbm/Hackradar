/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"], display: ["'Space Grotesk'", "Inter", "sans-serif"] },
      colors: {
        ink: { 950: "#05070f", 900: "#0a0e1c", 850: "#0e1326", 800: "#131a33", 700: "#1c2547", 600: "#2a3563" },
        brand: { 400: "#6aa8ff", 500: "#3b82f6", 600: "#2563eb" },
        violet: { 400: "#a78bfa", 500: "#8b5cf6", 600: "#7c3aed" },
      },
      boxShadow: { glow: "0 0 0 1px rgba(99,102,241,.25), 0 10px 40px -10px rgba(99,102,241,.45)" },
    },
  },
  plugins: [],
};
