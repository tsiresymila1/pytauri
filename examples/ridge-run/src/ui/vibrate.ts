/** Where there is a motor: Android. */
export const vibrate = (ms: number) => void navigator.vibrate?.(Math.round(ms));
