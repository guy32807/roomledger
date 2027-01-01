import type { ComponentProps } from "react";
import { go } from "../router";

export default function Form({ action, ...props }: ComponentProps<"form"> & { action: string }) {
  return (
    <form
      {...props}
      onSubmit={(e) => {
        e.preventDefault();
        const fields = [...new FormData(e.currentTarget)].map(([name, value]) => [name, String(value)]);
        void go(`${action}?${new URLSearchParams(fields)}`);
      }}
    />
  );
}
