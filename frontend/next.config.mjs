export default {
  output: "export",
  distDir: process.env.NEXT_PUBLIC_SPECGUARD_SHOWCASE === "1" ? "out-showcase" : {
    hosted: "out-hosted",
    controlled: "out-controlled",
  }[process.env.NEXT_PUBLIC_SPECGUARD_PROFILE] ?? ".next",
  poweredByHeader: false,
  reactStrictMode: true,
};
