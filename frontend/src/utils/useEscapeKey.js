import { useEffect } from 'react';

// Invoke `onEscape` when the user presses Escape while `active` (e.g. a modal).
export default function useEscapeKey(onEscape, active = true) {
  useEffect(() => {
    if (!active) return undefined;
    const handler = (e) => {
      if (e.key === 'Escape') onEscape();
    };
    document.addEventListener('keydown', handler);
    return () => document.removeEventListener('keydown', handler);
  }, [onEscape, active]);
}
