// The bytes of a file a person chose, and those bytes as standard base64
// (docs/specs/m4-7-1-inspections.md, "Where the bytes travel"): what the
// form that adds a photograph sends as `image_base64`. The page works out
// no digest and states no type: the server reads what a file is from its
// own bytes.
//
// The file is read by a `FileReader`, which every browser has on plain
// HTTP as well. Nothing here keeps a file, shows one or hands one over.

/** The bytes of a chosen file, read whole. It fails where the browser
 * cannot read the file. */
export function bytesOf(file: File): Promise<Uint8Array> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const { result } = reader;
      if (result === null || typeof result === "string") {
        reject(new Error("The file was not read as bytes."));
        return;
      }
      resolve(new Uint8Array(result));
    };
    reader.onerror = () => {
      reject(reader.error ?? new Error("The file could not be read."));
    };
    reader.readAsArrayBuffer(file);
  });
}

// How many bytes are written as characters at a time: a function takes
// only so many arguments.
const STEP = 0x8000;

/**
 * Bytes as standard base64 (RFC 4648, section 4): the alphabet that ends
 * in `+` and `/`, with `=` to fill the last group, and no line break. No
 * bytes are an empty text.
 */
export function base64Of(bytes: Uint8Array): string {
  let characters = "";
  for (let start = 0; start < bytes.length; start += STEP) {
    characters += String.fromCharCode(...bytes.subarray(start, start + STEP));
  }
  return btoa(characters);
}
