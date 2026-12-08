
import { Suspense } from "react";
import Workspace from "@/components/workspace/workspace";

export default function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <>
      <Suspense fallback={null}>
        <Workspace />
      </Suspense>

      {children}
    </>
  );
}
