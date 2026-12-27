import React, { useState, useRef, useEffect, useCallback } from 'react';
import { cn } from '../../utils/cn';
import { AnimatePresence, motion } from 'framer-motion';

export const Tooltip = ({
  children,
  content,
  position = 'top',
  delay = 150,
  className
}) => {
  const [isVisible, setIsVisible] = useState(false);
  const [adjustedPosition, setAdjustedPosition] = useState(position);
  const [clampStyle, setClampStyle] = useState({});
  const triggerRef = useRef(null);
  const tooltipRef = useRef(null);
  const timerRef = useRef(null);

  const showTooltip = () => {
    timerRef.current = setTimeout(() => {
      setIsVisible(true);
    }, delay);
  };

  const hideTooltip = () => {
    if (timerRef.current) clearTimeout(timerRef.current);
    setIsVisible(false);
  };

  // Safe boundary positioning
  const checkBounds = useCallback(() => {
    if (!tooltipRef.current || !triggerRef.current) return;
    const rect = tooltipRef.current.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;

    let newPos = position;
    const newStyle = {};

    // Flip vertical if clipping viewport top/bottom
    if (position === 'top' && rect.top < 10) {
      newPos = 'bottom';
    } else if (position === 'bottom' && rect.bottom > vh - 10) {
      newPos = 'top';
    }

    // Clamp horizontal if clipping left/right
    if (rect.right > vw - 12) {
      const overflow = rect.right - (vw - 12);
      newStyle.transform = `translateX(calc(-50% - ${overflow}px))`;
    } else if (rect.left < 12) {
      const underflow = 12 - rect.left;
      newStyle.transform = `translateX(calc(-50% + ${underflow}px))`;
    }

    setAdjustedPosition(newPos);
    setClampStyle(newStyle);
  }, [position]);

  useEffect(() => {
    if (isVisible) {
      checkBounds();
      window.addEventListener('resize', checkBounds);
      return () => window.removeEventListener('resize', checkBounds);
    }
  }, [isVisible, checkBounds]);

  const handleKeyDown = (e) => {
    if (e.key === 'Escape') {
      e.stopPropagation();
      hideTooltip();
    }
  };

  const positionClasses = {
    top: 'bottom-full left-1/2 -translate-x-1/2 mb-2',
    bottom: 'top-full left-1/2 -translate-x-1/2 mt-2',
    left: 'right-full top-1/2 -translate-y-1/2 mr-2',
    right: 'left-full top-1/2 -translate-y-1/2 ml-2',
  };

  if (!content) return children;

  return (
    <div
      ref={triggerRef}
      className="relative inline-flex items-center"
      onMouseEnter={showTooltip}
      onMouseLeave={hideTooltip}
      onFocus={showTooltip}
      onBlur={hideTooltip}
      onKeyDown={handleKeyDown}
    >
      {children}
      <AnimatePresence>
        {isVisible && (
          <motion.div
            ref={tooltipRef}
            initial={{ opacity: 0, scale: 0.94 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.94 }}
            transition={{ duration: 0.12, ease: 'easeOut' }}
            role="tooltip"
            style={clampStyle}
            className={cn(
              "absolute z-50 whitespace-nowrap rounded-md px-2.5 py-1 text-xs font-medium shadow-md pointer-events-none select-none",
              "bg-secondary-900 text-white dark:bg-surface-elevated dark:text-text-primary dark:border dark:border-border/80",
              positionClasses[adjustedPosition],
              className
            )}
          >
            {content}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};
