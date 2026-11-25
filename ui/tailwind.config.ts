import type { Config } from "tailwindcss";

export default {
  content: ["./src/**/*.{html,js,svelte,ts}"],
  theme: {
    extend: {
      colors: {
        blurple: {
          bg: "#191a28",
          surface: "#222436",
          elevated: "#2a2b3c",
          border: "#353648",
          primary: "#ae89ff",
          secondary: "#fd7da6",
          tertiary: "#75beff",
          warning: "#f8e789",
          text: "#e4e1ee",
          muted: "#8f8c9d",
        },
      },
    },
  },
  plugins: [],
} satisfies Config;
