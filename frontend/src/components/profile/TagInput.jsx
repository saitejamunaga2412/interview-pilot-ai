import React, { useState, useRef } from "react";
import { FiX } from "react-icons/fi";

function TagInput({ label, tags = [], onChange, placeholder = "Add new...", error }) {
  const [inputValue, setInputValue] = useState("");
  const inputRef = useRef(null);

  // Ensure tags is always an array
  const safeTags = Array.isArray(tags) ? tags : [];

  const addTag = (value) => {
    const trimmed = value.trim();
    if (!trimmed) return;

    // Prevent duplicates (case-insensitive check)
    if (safeTags.some((tag) => tag.toLowerCase() === trimmed.toLowerCase())) {
      setInputValue("");
      return;
    }

    const updatedTags = [...safeTags, trimmed];
    onChange(updatedTags);
    setInputValue("");
  };

  const handleRemoveTag = (indexToRemove) => {
    const updatedTags = safeTags.filter((_, idx) => idx !== indexToRemove);
    onChange(updatedTags);
  };

  const handleInputChange = (e) => {
    const value = e.target.value;

    // If input contains a comma, we handle comma-separated values (like copy-pasting)
    if (value.includes(",")) {
      const parts = value.split(",");
      const lastPart = parts.pop();
      const currentTags = [...safeTags];
      let updated = false;

      parts.forEach((part) => {
        const trimmed = part.trim();
        if (trimmed && !currentTags.some((t) => t.toLowerCase() === trimmed.toLowerCase())) {
          currentTags.push(trimmed);
          updated = true;
        }
      });

      if (updated) {
        onChange(currentTags);
      }
      setInputValue(lastPart);
    } else {
      setInputValue(value);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      addTag(inputValue);
    } else if (e.key === "Backspace" && !inputValue) {
      if (safeTags.length > 0) {
        handleRemoveTag(safeTags.length - 1);
      }
    }
  };

  const handleBlur = () => {
    if (inputValue.trim()) {
      addTag(inputValue);
    }
  };

  const handleContainerClick = () => {
    if (inputRef.current) {
      inputRef.current.focus();
    }
  };

  return (
    <div className="w-full">
      {label && (
        <label className="block text-xs font-semibold text-text-secondary uppercase tracking-wider mb-1.5">
          {label}
        </label>
      )}
      <div
        onClick={handleContainerClick}
        className={`flex flex-wrap gap-2 items-center w-full border rounded-xl p-2 text-sm transition min-h-[46px] bg-surface cursor-text ${
          error
            ? "border-rose-500 focus-within:border-rose-500 focus-within:ring-1 focus-within:ring-rose-500 bg-rose-500/5"
            : "border-border focus-within:border-primary-500 focus-within:ring-1 focus-within:ring-primary-500"
        }`}
      >
        {safeTags.map((tag, idx) => (
          <span
            key={idx}
            className="inline-flex items-center gap-1.5 bg-primary-500/10 border border-primary-500/25 text-primary-700 dark:text-primary-300 pl-3 pr-2 py-1 rounded-lg text-xs font-semibold select-none"
          >
            <span>{tag}</span>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                handleRemoveTag(idx);
              }}
              className="text-primary-600 dark:text-primary-400 hover:text-rose-500 transition cursor-pointer focus:outline-none"
            >
              <FiX className="w-3.5 h-3.5" />
            </button>
          </span>
        ))}
        <input
          ref={inputRef}
          type="text"
          value={inputValue}
          onChange={handleInputChange}
          onKeyDown={handleKeyDown}
          onBlur={handleBlur}
          placeholder={safeTags.length === 0 ? placeholder : ""}
          className="flex-1 min-w-[120px] bg-transparent outline-none py-0.5 px-2 text-sm text-text-primary placeholder:text-text-muted border-none focus:ring-0"
        />
      </div>
      {error && <p className="text-xs text-rose-600 dark:text-rose-400 font-medium mt-1">{error}</p>}
    </div>
  );
}

export default TagInput;
