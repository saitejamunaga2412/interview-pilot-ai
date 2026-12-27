import React, { useState, useEffect, useRef, useCallback } from 'react';
import { cn } from '../../utils/cn';
import { AnimatePresence, motion } from 'framer-motion';

export const Popover = ({
  children,
  content,
  position = 'bottom',
  align = 'center',
  className
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [adjustedPosition, setAdjustedPosition] = useState(position);
  const [adjustedAlign, setAdjustedAlign] = useState(align);
  const popoverRef = useRef(null);
  const contentRef = useRef(null);
  const triggerRef = useRef(null);

  // Viewport Boundary Detection
  const checkBounds = useCallback(() => {
    if (!contentRef.current || !triggerRef.current) return;
    const rect = contentRef.current.getBoundingClientRect();
    const vw = window.innerWidth;
    const vh = window.innerHeight;

    let newAlign = align;
    let newPos = position;

    // Horizontal overflow check
    if (rect.right > vw - 12) {
      newAlign = 'end';
    } else if (rect.left < 12) {
      newAlign = 'start';
    }

    // Vertical overflow check
    if (position === 'bottom' && rect.bottom > vh - 12) {
      const triggerRect = triggerRef.current.getBoundingClientRect();
      if (triggerRect.top > rect.height + 20) {
        newPos = 'top';
      }
    } else if (position === 'top' && rect.top < 12) {
      newPos = 'bottom';
    }

    setAdjustedAlign(newAlign);
    setAdjustedPosition(newPos);
  }, [align, position]);

  useEffect(() => {
    if (isOpen) {
      // Run boundary check after content is rendered
      const timer = setTimeout(checkBounds, 10);
      window.addEventListener('resize', checkBounds);
      return () => {
        clearTimeout(timer);
        window.removeEventListener('resize', checkBounds);
      };
    }
  }, [isOpen, checkBounds]);

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (popoverRef.current && !popoverRef.current.contains(event.target)) {
        setIsOpen(false);
      }
    };
    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, [isOpen]);

  const handleEscape = (e) => {
    if (e.key === 'Escape') {
      e.stopPropagation();
      setIsOpen(false);
      if (triggerRef.current) {
        triggerRef.current.focus();
      }
    }
  };

  const getPlacementClasses = () => {
    if (adjustedPosition === 'top') {
      if (adjustedAlign === 'start') return 'bottom-full left-0 mb-2';
      if (adjustedAlign === 'end') return 'bottom-full right-0 mb-2';
      return 'bottom-full left-1/2 -translate-x-1/2 mb-2';
    }
    if (adjustedPosition === 'bottom') {
      if (adjustedAlign === 'start') return 'top-full left-0 mt-2';
      if (adjustedAlign === 'end') return 'top-full right-0 mt-2';
      return 'top-full left-1/2 -translate-x-1/2 mt-2';
    }
    if (adjustedPosition === 'left') {
      return 'right-full top-1/2 -translate-y-1/2 mr-2';
    }
    if (adjustedPosition === 'right') {
      return 'left-full top-1/2 -translate-y-1/2 ml-2';
    }
    return 'top-full left-1/2 -translate-x-1/2 mt-2';
  };

  return (
    <div className="relative inline-block" ref={popoverRef} onKeyDown={handleEscape}>
      <div
        ref={triggerRef}
        onClick={() => setIsOpen((prev) => !prev)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            setIsOpen((prev) => !prev);
          }
        }}
        role="button"
        tabIndex={0}
        aria-haspopup="dialog"
        aria-expanded={isOpen}
        className="focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 rounded-lg cursor-pointer"
      >
        {children}
      </div>
      <AnimatePresence>
        {isOpen && (
          <motion.div
            ref={contentRef}
            role="dialog"
            aria-modal="false"
            initial={{ opacity: 0, scale: 0.96 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.96 }}
            transition={{ duration: 0.15, ease: 'easeOut' }}
            className={cn(
              "absolute z-50 w-64 max-w-[calc(100vw-24px)] rounded-xl border border-border bg-surface p-4 shadow-xl text-text-primary",
              getPlacementClasses(),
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
