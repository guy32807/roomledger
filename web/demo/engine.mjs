/** RoomLedger in one page: its Python in Pyodide, and its PostgreSQL in PGlite. The page's worker and the test both start
 * it from here. */
import { PGlite } from "@electric-sql/pglite";
import { btree_gist } from "@electric-sql/pglite/contrib/btree_gist";
import { citext } from "@electric-sql/pglite/contrib/citext";
import { scrypt } from "@noble/hashes/scrypt.js";

export const HOME = "/home/pyodide/demo";

export async function createEngine({ python, files, packages = [] }) {
  const pg = new PGlite({ relaxedDurability: true, extensions: { btree_gist, citext } });
  await Promise.all([pg.waitReady, python.loadPackage(["pydantic", "fastapi", ...packages], { messageCallback: () => {} })]);
  python.registerJsModule("demo_host", {
    talk: (bytes) => pg.execProtocolRawSync(bytes),
    scrypt: (password, salt, N, r, p) => scrypt(password, salt, { N, r, p, dkLen: 64 }),
  });
  for (const [name, text] of Object.entries(files)) {
    python.FS.mkdirTree(`${HOME}/${name}`.replace(/\/[^/]*$/, ""));
    python.FS.writeFile(`${HOME}/${name}`, text);
  }
  const demo = python.runPython(`import sys\nsys.path.insert(0, "${HOME}")\nfrom start import demo\ndemo`);
  return {
    demo,
    ask: async (method, address, body = "", session = "", tell, number = 0) => JSON.parse(await demo.ask(method, address, body, session, tell, number)),
    leave: (number) => demo.leave(number),
  };
}
