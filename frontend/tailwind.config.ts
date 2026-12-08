import type { Config } from "tailwindcss";
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: { extend: { colors: { navy: "#0B1F3A", navy2: "#14365D", cyan: "#00B4D8", cyanDark: "#0077B6" } } },
  plugins: [],
} satisfies Config;
