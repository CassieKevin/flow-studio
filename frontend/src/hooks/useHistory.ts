import { useCallback, useEffect, useMemo, useState } from "react";
import type { Workflow } from "../types";

const EMPTY_WORKFLOW: Workflow = { nodes: [], edges: [] };
const MAX_HISTORY = 80;

interface HistoryState {
  past: Workflow[];
  present: Workflow;
  future: Workflow[];
}

export function useHistory(initial: Workflow = EMPTY_WORKFLOW) {
  const [state, setState] = useState<HistoryState>({ past: [], present: initial, future: [] });

  const commit = useCallback((next: Workflow | ((current: Workflow) => Workflow)) => {
    setState((current) => {
      const resolved = typeof next === "function" ? next(current.present) : next;
      return {
        past: [...current.past.slice(-(MAX_HISTORY - 1)), current.present],
        present: resolved,
        future: [],
      };
    });
  }, []);

  const reset = useCallback((workflow: Workflow) => {
    setState({ past: [], present: workflow, future: [] });
  }, []);

  const undo = useCallback(() => {
    setState((current) => {
      if (!current.past.length) {
        return current;
      }
      const previous = current.past[current.past.length - 1];
      return {
        past: current.past.slice(0, -1),
        present: previous,
        future: [current.present, ...current.future],
      };
    });
  }, []);

  const redo = useCallback(() => {
    setState((current) => {
      if (!current.future.length) {
        return current;
      }
      const [next, ...rest] = current.future;
      return {
        past: [...current.past, current.present],
        present: next,
        future: rest,
      };
    });
  }, []);

  const keyboard = useMemo(
    () => (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) {
        return;
      }
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "z") {
        event.preventDefault();
        if (event.shiftKey) {
          redo();
        } else {
          undo();
        }
      }
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "y") {
        event.preventDefault();
        redo();
      }
    },
    [undo, redo],
  );

  useEffect(() => {
    window.addEventListener("keydown", keyboard);
    return () => window.removeEventListener("keydown", keyboard);
  }, [keyboard]);

  return {
    workflow: state.present,
    commit,
    reset,
    undo,
    redo,
    canUndo: state.past.length > 0,
    canRedo: state.future.length > 0,
  };
}
