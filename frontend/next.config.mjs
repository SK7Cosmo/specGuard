export default {
  output: "export",
  distDir: {
    hosted: "out-hosted",
    controlled: "out-controlled",
  }[process.env.NEXT_PUBLIC_SPECGUARD_PROFILE] ?? ".next",
  poweredByHeader: false,
  reactStrictMode: true,
};
