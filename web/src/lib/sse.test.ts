import { test } from "node:test";
import assert from "node:assert/strict";
import { readEvents } from "./sse.ts";

/** A stream that delivers `text` in the given pieces, as a network would. */
function stream(...pieces: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  return new ReadableStream({
    start(c) {
      pieces.forEach((p) => c.enqueue(encoder.encode(p)));
      c.close();
    },
  });
}

test("events split across chunks, with pings, come out whole", async () => {
  const body = stream(
    'event: step\r\ndata: {"name": "retrieve", "ms": 41}\r\n\r\n: ping\r\n\r\nevent: ans',
    'wer\ndata: {"text": "a\\nb"}\n\n',
  );
  const got = [];
  for await (const e of readEvents(body)) got.push(e);
  assert.deepEqual(got, [
    { event: "step", data: { name: "retrieve", ms: 41 } },
    { event: "answer", data: { text: "a\nb" } },
  ]);
});
