import { z } from "zod";
export const demo =
  z
    .enum(["true", "false"])
    .default("true")
    .parse(process.env.NEXT_PUBLIC_DEMO_MODE) === "true";
