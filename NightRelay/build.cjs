const fs = require("fs");
const code = require("esbuild").buildSync({
  entryPoints: ["main.js"],
  bundle: true,
  write: false,
  minify: true,
  legalComments: "inline",
  target: "es2021",
}).outputFiles[0].text;
const license = fs.readFileSync("node_modules/three/LICENSE", "utf8");
fs.writeFileSync(
  "Night Relay.html",
  fs
    .readFileSync("shell.html", "utf8")
    .replace(
      "<!--build-->",
      () =>
        "<!-- Three.js\n" +
        license +
        " -->\n<script>" +
        code.replace(/<\/script/gi, "<\\/script") +
        "</script>",
    ),
);
