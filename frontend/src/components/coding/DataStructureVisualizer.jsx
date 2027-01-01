import React from 'react';
import { motion } from 'framer-motion';

// Reusable Data Structure Visualizer Engine
export const DataStructureVisualizer = ({ type, data, activeIndices = [], pointers = {} }) => {
  if (type === 'Array' || type === 'String') {
    return (
      <div className="flex flex-wrap gap-2 justify-center items-center p-6 bg-surface-2 border border-border rounded-2xl overflow-x-auto min-h-[120px]">
        {data.map((item, idx) => {
          const isActive = activeIndices.includes(idx);
          // Check for pointers pointing to this index (e.g. { "i": 0, "j": 4 })
          const currentPointers = Object.keys(pointers).filter(p => pointers[p] === idx);
          
          return (
            <div key={idx} className="relative flex flex-col items-center">
              {currentPointers.length > 0 && (
                <div className="absolute -top-8 flex gap-1">
                  {currentPointers.map(p => (
                    <motion.div 
                      key={p}
                      initial={{ y: -5, opacity: 0 }}
                      animate={{ y: 0, opacity: 1 }}
                      className="bg-primary-600 text-white text-[10px] font-bold px-1.5 py-0.5 rounded shadow-xs"
                    >
                      {p} ↓
                    </motion.div>
                  ))}
                </div>
              )}
              
              <motion.div 
                animate={{ 
                  scale: isActive ? 1.1 : 1,
                  backgroundColor: isActive ? '#704BFF' : 'var(--color-surface, #211F29)',
                  borderColor: isActive ? '#A18BFF' : 'var(--color-border, #333)'
                }}
                className={`w-12 h-12 flex items-center justify-center rounded-xl border-2 font-mono text-base font-bold shadow-xs
                  ${isActive ? 'text-white shadow-primary-500/40 z-10' : 'text-text-primary'}`}
              >
                {item}
              </motion.div>
              
              <div className="text-[10px] text-text-muted mt-2 font-mono">{idx}</div>
            </div>
          );
        })}
      </div>
    );
  }

  // Placeholder for Trees/Graphs
  return (
    <div className="flex items-center justify-center p-8 bg-surface-2 rounded-2xl text-text-muted font-mono text-xs border border-border border-dashed">
       {type} Visualizer Engine (Engine Ready for Expansion)
    </div>
  );
};
