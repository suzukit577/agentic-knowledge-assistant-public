/** Reveal short replies progressively unless the user prefers reduced motion. */

import { useEffect, useState } from "react";
import { progressiveTextFrames } from "../progressiveText";

const CHARACTERS_PER_FRAME = 2;
const FRAME_INTERVAL_MS = 32;

export function useProgressiveText(text: string) {
  const [visibleText, setVisibleText] = useState("");

  useEffect(() => {
    const frames = progressiveTextFrames(text, CHARACTERS_PER_FRAME);
    // Animate locally for users who allow motion while keeping the network response intact.
    if (
      frames.length < 2 ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      setVisibleText(text);
      return;
    }

    let frameIndex = 0;
    setVisibleText(frames[frameIndex]);
    const timer = window.setInterval(() => {
      frameIndex += 1;
      setVisibleText(frames[frameIndex]);
      if (frameIndex === frames.length - 1) window.clearInterval(timer);
    }, FRAME_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [text]);

  return {
    visibleText,
    isComplete: visibleText === text,
  };
}
