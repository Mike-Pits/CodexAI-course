// Write tools are deliberately separate from the model's pre-approval tools.
// Only the controller creates this authorization after an explicit UI decision.
const tools={
 async save_approved_plan({domain,run,authorization}){
  if(authorization?.planId!==run.id||authorization?.approved!==true||run.status!=='awaiting_confirmation')throw new Error('Нет разрешения на этот конкретный план');
  await domain.confirm(run);
  if(run.verification?.passed!==true)throw new Error('Сохранение не подтверждено повторным чтением');
  return {saved:true,verification:run.verification};
 }
};
export async function dispatchApprovedTool(name,args){
 if(!Object.hasOwn(tools,name))throw new Error('Неизвестный разрешённый инструмент');
 const entry={time:new Date().toISOString(),tool:name,source:'controller_after_user_confirmation',arguments:{planId:args.authorization?.planId}};args.run.trace.push(entry);
 try{const result=await tools[name](args);entry.result=result;return result;}catch(e){entry.error=e.message;throw e;}
}
