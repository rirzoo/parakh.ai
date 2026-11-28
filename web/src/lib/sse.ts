/** One Server-Sent Event: its `event:` name and its `data:` parsed as JSON. */
export type SseEvent = { event: string; data: unknown };

/**
 * The events of an SSE body as they arrive. `EventSource` only does GET, and /ask is a POST, so the stream is read
 * from `fetch`. Events are separated by a blank line; lines starting with ":" are keep-alive comments.
 */
export async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<SseEvent> {
  const decoder = new TextDecoder();
  let buffer = "";
  for await (const chunk of body as unknown as AsyncIterable<Uint8Array>) {
    buffer += decoder.decode(chunk, { stream: true }).replace(/\r\n?/g, "\n");
    let end;
    while ((end = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      let event = "message";
      const data: string[] = [];
      for (const line of block.split("\n")) {
        const [field, value] = splitField(line);
        if (field === "event") event = value;
        else if (field === "data") data.push(value);
      }
      if (data.length) yield { event, data: JSON.parse(data.join("\n")) };
    }
  }
}

function splitField(line: string): [string, string] {
  const i = line.indexOf(":");
  if (i <= 0) return ["", ""]; // a comment (":ping") or a stray line
  const value = line.slice(i + 1);
  return [line.slice(0, i), value.startsWith(" ") ? value.slice(1) : value];
}
