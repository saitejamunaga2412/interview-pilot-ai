import React from "react";
import { motion } from "framer-motion";

/**
 * Lightweight editorial route entrance transition.
 * Honors `<MotionConfig reducedMotion="user">` automatically without delaying interactive elements.
 */
export function PageTransition({ routeKey, children, className = "" }) {
  return (
    <motion.div
      key={routeKey}
      initial={{ opacity: 0.92, y: 5 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18, ease: [0.16, 1, 0.3, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

/**
 * Smooth section reveal wrapper with subtle hover border elevation where interactive.
 */
export function SectionSurface({ children, className = "" }) {
  return (
    <motion.section
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.24, ease: [0.16, 1, 0.3, 1] }}
      className={className}
    >
      {children}
    </motion.section>
  );
}
