import { z } from "zod";
const tools = [
  {
    name: "system.echo",
    description: "Return a message unchanged",
    inputSchema: {
      type: "object",
      properties: { message: { type: "string", maxLength: 512 } },
      required: ["message"],
      additionalProperties: false,
    },
  },
  {
    name: "system.status",
    description: "Inspect this demo environment",
    inputSchema: {
      type: "object",
      properties: {},
      additionalProperties: false,
    },
  },
];
export const methods = ["tools/list", "system.echo", "system.status"] as const;
export type Action = (typeof methods)[number];
export function request(action: Action, message: string, id: number) {
  return {
    jsonrpc: "2.0",
    id,
    ...(action === "tools/list"
      ? { method: action, params: undefined }
      : {
          method: "tools/call",
          params: {
            name: action,
            arguments: action === "system.echo" ? { message } : {},
          },
        }),
  };
}
export function respond(input: unknown) {
  const parsed = z
    .object({
      jsonrpc: z.literal("2.0"),
      id: z.number().int(),
      method: z.string(),
      params: z.unknown().optional(),
    })
    .safeParse(input);
  if (!parsed.success)
    return {
      jsonrpc: "2.0",
      id: null,
      error: { code: -32600, message: "Invalid request" },
    };
  const { id, method, params } = parsed.data;
  const base = { jsonrpc: "2.0", id };
  if (method === "tools/list") return { ...base, result: { tools } };
  if (method !== "tools/call")
    return { ...base, error: { code: -32601, message: "Method not found" } };
  const call = z
    .discriminatedUnion("name", [
      z.object({
        name: z.literal("system.echo"),
        arguments: z.strictObject({ message: z.string().max(512) }),
      }),
      z.object({
        name: z.literal("system.status"),
        arguments: z.strictObject({}),
      }),
    ])
    .safeParse(params);
  if (!call.success)
    return {
      ...base,
      error: { code: -32602, message: "Invalid tool or arguments" },
    };
  const text =
    call.data.name === "system.echo"
      ? call.data.arguments.message
      : "Demo mode · browser only";
  return { ...base, result: { content: [{ type: "text", text }] } };
}
