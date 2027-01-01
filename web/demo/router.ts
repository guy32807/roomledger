/** Moves one of the two screens to another of RoomLedger's pages, or draws the same page again. */
let draw: () => Promise<void> = async () => {};

export function onDraw(work: () => Promise<void>) {
  draw = work;
  window.addEventListener("popstate", () => void draw());
}

export const refresh = () => draw();

export function go(address: string) {
  window.history.pushState(null, "", address);
  return draw();
}
