import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { WebStandardStreamableHTTPServerTransport } from "@modelcontextprotocol/sdk/server/webStandardStreamableHttp.js";
import { z } from "zod";

interface Env { KEY_HASH: string }
const json = (data: object) => ({content:[{type:"text" as const,text:JSON.stringify(data)}],structuredContent:{ok:true,data}});
export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    const token = req.headers.get("authorization")?.match(/^Bearer ([^\s]{1,512})$/i)?.[1];
    if (!token || !env.KEY_HASH) return new Response(null,{status:401,headers:{"WWW-Authenticate":"Bearer"}});
    const digest = new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(token)));
    const hex = Array.from(digest,b=>b.toString(16).padStart(2,"0")).join("");
    let mismatch = env.KEY_HASH.length ^ hex.length;
    for(let i=0;i<hex.length;i++) mismatch |= hex.charCodeAt(i)^env.KEY_HASH.charCodeAt(i);
    if(mismatch) return new Response(null,{status:401,headers:{"WWW-Authenticate":"Bearer"}});
    if(req.method!=="POST") return new Response(null,{status:405,headers:{Allow:"POST"}});
    const server = new McpServer({name:"AetherMCP Edge",version:"0.2.0"});
    server.registerTool("server_health",{description:"Check the live edge service.",inputSchema:{}},async()=>json({status:"ok",runtime:"edge",utc:new Date().toISOString()}));
    server.registerTool("text_statistics",{description:"Count words, Unicode code points and UTF-8 bytes.",inputSchema:{text:z.string().max(32768)}},async({text})=>json({words:text.match(/\S+/gu)?.length||0,characters:[...text].length,bytes:new TextEncoder().encode(text).length}));
    server.registerTool("convert_time",{description:"Convert an ISO timestamp to an IANA timezone.",inputSchema:{timestamp:z.string().datetime({offset:true}),zone:z.string().max(80)}},async({timestamp,zone})=>json({local:new Intl.DateTimeFormat("en-GB",{dateStyle:"full",timeStyle:"long",timeZone:zone}).format(new Date(timestamp))}));
    const transport = new WebStandardStreamableHTTPServerTransport({sessionIdGenerator:undefined,enableJsonResponse:true});
    await server.connect(transport);
    try { return await transport.handleRequest(req); }
    finally { await server.close(); }
  }
};
