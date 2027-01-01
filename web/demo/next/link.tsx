import type { ComponentProps } from "react";
import { go } from "../router";

export default function Link(props: ComponentProps<"a"> & { href: string }) {
  return (
    <a
      {...props}
      onClick={(e) => {
        if (e.metaKey || e.ctrlKey || e.shiftKey) return;
        e.preventDefault();
        void go(props.href);
      }}
    />
  );
}
