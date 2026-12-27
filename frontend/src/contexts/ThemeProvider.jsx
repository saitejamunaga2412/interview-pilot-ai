import React, { createContext, useContext, useEffect, useState } from 'react';
import { lightTokens, darkTokens } from '../theme/tokens';

// Create a ThemeContext that provides the current theme ("light" | "dark")
// and a toggle function. The provider injects CSS variables into the document
// root based on the token definitions above.

const ThemeContext = createContext({ theme: 'light', toggleTheme: () => {} });

export const ThemeProvider = ({ children }) => {
  // Initialise theme from localStorage or default to "dark" for better contrast.
  const [theme, setTheme] = useState(() => {
    const saved = localStorage.getItem('theme');
    return saved || 'dark';
  });

  // Apply CSS variables whenever the theme changes.
  useEffect(() => {
    const root = document.documentElement;
    const tokens = theme === 'light' ? lightTokens : darkTokens;
    // Apply each token as a CSS custom property.
    Object.entries(tokens).forEach(([key, value]) => {
      root.style.setProperty(key, value);
      // Also map to legacy CSS variable names if applicable
      const legacyKey = key.replace(/^--color-/, '--');
      if (legacyKey !== key) {
        root.style.setProperty(legacyKey, value);
      }
    });
    // Also keep a class for easy dark/light selectors (useful for existing Tailwind rules).
    root.classList.remove('light', 'dark');
    root.classList.add(theme);
    localStorage.setItem('theme', theme);
  }, [theme]);

  const toggleTheme = () => setTheme(prev => (prev === 'light' ? 'dark' : 'light'));

  return (
    <ThemeContext.Provider value={{ theme, toggleTheme }}>
      {children}
    </ThemeContext.Provider>
  );
};

export const useTheme = () => useContext(ThemeContext);
