import {mkdirSync} from 'node:fs';
import {dirname} from 'node:path';
import {DatabaseSync} from 'node:sqlite';
export function store(path){mkdirSync(dirname(path),{recursive:true});const db=new DatabaseSync(path);db.exec('CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL)');return {get:(k,d)=>{const r=db.prepare('SELECT value FROM state WHERE key=?').get(k);return r?JSON.parse(r.value):d;},set:(k,v)=>db.prepare('INSERT OR REPLACE INTO state VALUES (?,?)').run(k,JSON.stringify(v)),transaction:fn=>{db.exec('BEGIN IMMEDIATE');try{const r=fn();db.exec('COMMIT');return r;}catch(e){db.exec('ROLLBACK');throw e;}}};}
