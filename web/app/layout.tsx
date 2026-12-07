import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Orqen — The execution layer for autonomous intelligence",
  description: "Build, orchestrate, and execute autonomous agents with a programmable runtime.",
};

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
