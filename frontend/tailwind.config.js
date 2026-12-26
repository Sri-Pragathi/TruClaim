/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          50: "var(--color-navy-50)",
          100: "var(--color-navy-100)",
          600: "var(--color-navy-600)",
          700: "var(--color-navy-700)",
          800: "var(--color-navy-800)",
          900: "var(--color-navy-900)",
          950: "var(--color-navy-950)"
        },
        gold: {
          50: "var(--color-gold-50)",
          100: "var(--color-gold-100)",
          300: "var(--color-gold-300)",
          400: "var(--color-gold-400)",
          500: "var(--color-gold-500)",
          600: "var(--color-gold-600)",
          700: "var(--color-gold-700)"
        },
        horizon: {
          50: "var(--color-blue-50)",
          100: "var(--color-blue-100)",
          400: "var(--color-blue-400)",
          500: "var(--color-blue-500)",
          600: "var(--color-blue-600)",
          700: "var(--color-blue-700)"
        },
        surface: {
          canvas: "var(--bg-canvas)",
          card: "var(--bg-surface)",
          muted: "var(--bg-surface-muted)",
          elevated: "var(--bg-surface-elevated)"
        },
        ink: {
          primary: "var(--text-primary)",
          secondary: "var(--text-secondary)",
          muted: "var(--text-muted)",
          inverse: "var(--text-inverse)"
        },
        line: {
          subtle: "var(--border-subtle)",
          default: "var(--border-default)",
          strong: "var(--border-strong)"
        },
        status: {
          success: "var(--color-success-600)",
          "success-bg": "var(--color-success-50)",
          "success-border": "var(--color-success-border)",
          warning: "var(--color-warning-600)",
          "warning-bg": "var(--color-warning-50)",
          "warning-border": "var(--color-warning-border)",
          high: "var(--color-high-600)",
          "high-bg": "var(--color-high-50)",
          "high-border": "var(--color-high-border)",
          danger: "var(--color-danger-600)",
          "danger-bg": "var(--color-danger-50)",
          "danger-border": "var(--color-danger-border)",
          info: "var(--color-info-600)",
          "info-bg": "var(--color-info-50)",
          "info-border": "var(--color-info-border)"
        }
      },
      fontFamily: {
        heading: ["Sora", "ui-sans-serif", "system-ui", "sans-serif"],
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"]
      },
      borderRadius: {
        sm: "var(--radius-sm)",
        md: "var(--radius-md)",
        lg: "var(--radius-lg)",
        xl: "var(--radius-xl)",
        "2xl": "var(--radius-2xl)"
      },
      boxShadow: {
        xs: "var(--shadow-xs)",
        sm: "var(--shadow-sm)",
        md: "var(--shadow-md)",
        lg: "var(--shadow-lg)",
        "gold-glow": "var(--shadow-gold-glow)"
      }
    }
  },
  plugins: []
};
