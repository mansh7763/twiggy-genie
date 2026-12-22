import type { ReactNode } from "react";
import "./globals.css";

export const metadata = { title: "Twiggy Genie", description: "Order food by chat" };

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
