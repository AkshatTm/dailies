module.exports = {
  content: ["./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        background: "#0f172a",
        foreground: "#f8fafc",
        primary: { DEFAULT: "#22c55e", 50: "#f0fdf4" },
        muted: "rgb(100, 116, 139)",
      },
      fontFamily: {
        sans: ["Poppins", "sans-serif"],
        mono: ["Fira Code", "monospace"],
      },
      borderRadius: { lg: "0.5rem" },
    },
  },
};
