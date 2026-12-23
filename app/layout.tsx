import "@fontsource-variable/manrope";
import "./style.css";
export const metadata = {
  title: "AttentionMap AI · Workspace",
  description: "Analyze visual attention across responsive websites.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
