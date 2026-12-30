const fs=require('node:fs')
const path=require('node:path')
const {execFileSync}=require('node:child_process')
const assert=require('node:assert/strict')
const dir=fs.mkdtempSync(path.join(fs.mkdirSync('execucoes',{recursive:true})||path.resolve('execucoes'),'verificacao-'))
const executar=(nome,...args)=>execFileSync(process.execPath,[path.join(__dirname,nome),...args],{cwd:dir,stdio:'inherit'})
for(const f of ['comparar.html','treinos.jsonl'])fs.copyFileSync(f,path.join(dir,f))
executar('recortes.js',path.join(__dirname,'dados/The-Bots-ITAndroids.prefixo.gz'),'12','18','126')
executar('analisar.js')
for(const f of ['resultados.csv','lances.js']){
 assert.ok(fs.readFileSync(f).equals(fs.readFileSync(path.join(dir,f))),f+' divergiu da referência')
}
executar('medir.js')
console.log('Recortes e CSV reproduzidos. Saída em',dir)
