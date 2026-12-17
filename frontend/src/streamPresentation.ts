/** 通信chunkに左右されず、回答deltaを利用者が追える間隔で描画する */

const ANSWER_DELTA_DELAY_MS = 28;

export function presentationDelayMs(
  eventType: string,
  reducedMotion: boolean,
): number {
  // 動きを減らす設定では演出を挟まず、受信済みの回答をすぐ表示する
  if (reducedMotion || eventType !== "answer.delta") return 0;
  return ANSWER_DELTA_DELAY_MS;
}
