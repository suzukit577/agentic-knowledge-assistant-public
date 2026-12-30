/** Split a short reply into cumulative display frames. */

export function progressiveTextFrames(
  text: string,
  charactersPerFrame: number,
): string[] {
  if (!Number.isInteger(charactersPerFrame) || charactersPerFrame < 1) {
    throw new RangeError("charactersPerFrame must be a positive integer");
  }
  const characters = Array.from(text);
  const frames: string[] = [];
  for (
    let end = charactersPerFrame;
    end < characters.length;
    end += charactersPerFrame
  ) {
    frames.push(characters.slice(0, end).join(""));
  }
  if (characters.length > 0) frames.push(text);
  return frames;
}
