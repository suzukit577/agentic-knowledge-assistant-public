/** 短い受け答えを段階表示し、動きを減らす設定では演出を省く */

import { useEffect, useState } from "react";
import { progressiveTextFrames } from "../progressiveText";

const CHARACTERS_PER_FRAME = 2;
const FRAME_INTERVAL_MS = 32;

export function useProgressiveText(text: string) {
  const [visibleText, setVisibleText] = useState("");

  useEffect(() => {
    const frames = progressiveTextFrames(text, CHARACTERS_PER_FRAME);
    // Network上で文字を小分けにせず、動きを望む画面だけで読み進められる表示にする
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
