import {connect,call,content} from '../shared/legacy.mjs';
import {resolve} from 'node:path';
import {access,mkdir} from 'node:fs/promises';
import {file,sheet,reset} from './domain.mjs';
process.env.EXCEL_MCP_COMMAND ||= resolve('../Lesson_09/.venv/bin/excel-mcp-server');
await mkdir('lite/data',{recursive:true});let exists=true;try{await access(file);}catch{exists=false;}
const c=await connect('excel',{directory:resolve('lite/data')}),trace=[];
try{if(!exists)await call(c,'create_workbook',{path:file,sheets:[sheet]},trace);const result=await c.callTool({name:'describe_sheet',arguments:{path:file,sheet}});if(result.isError)await call(c,'create_sheet',{path:file,new_name:sheet},trace);}finally{await c.close();}
await reset(trace);console.log(JSON.stringify(trace));
