/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        canvas: "var(--ap-bg-canvas)",
        surface: "var(--ap-bg-surface)",
        elevated: "var(--ap-bg-elevated)",
        border: "var(--ap-border-primary)",
        foreground: "var(--ap-text-primary)",
        muted: "var(--ap-text-secondary)",
        accent: {
          DEFAULT: "var(--ap-accent)",
          hover: "var(--ap-accent-hover)",
        },
        status: {
          success: "var(--ap-status-success)",
          warning: "var(--ap-status-warning)",
          danger: "var(--ap-status-danger)",
          info: "var(--ap-status-info)",
          cyan: "var(--ap-status-cyan)",
        },
      },
      fontFamily: {
        sans: ["var(--ap-font-sans)"],
        mono: ["var(--ap-font-mono)"],
      },
      borderRadius: {
        card: "var(--ap-radius-card)",
        control: "var(--ap-radius-control)",
        pill: "var(--ap-radius-pill)",
      },
      spacing: {
        sidebar: "var(--ap-sidebar-width)",
        header: "var(--ap-header-height)",
      },
      maxWidth: {
        content: "var(--ap-content-max-width)",
      },
      boxShadow: {
        card: "inset 0 1px 0 0 rgba(230, 237, 243, 0.04)",
        "accent-glow": "0 0 0 1px rgba(59, 130, 246, 0.3), 0 0 20px -4px rgba(59, 130, 246, 0.25)",
      },
    },
  },
  plugins: [],
};
