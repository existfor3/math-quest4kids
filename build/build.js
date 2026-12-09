const fs=require('fs'), {minify}=require('terser'), pako=require('pako');
(async()=>{
  const A=require('path').join(__dirname,'..','app')+'/';
  const code=fs.readFileSync(A+'Content.gs','utf8')+'\n'+fs.readFileSync(A+'Code.gs','utf8');
  const mc=(await minify('function __mq(){'+code+'\nreturn {doGet:doGet,api:api};}',{compress:{passes:2},mangle:true})).code;
  let html=fs.readFileSync(A+'Index.html','utf8');
  const i=html.indexOf('<script>')+8, j=html.lastIndexOf('</script>');
  const ms=(await minify(html.slice(i,j),{compress:true,mangle:false})).code;   // 前端不改名，保留全域函式名稱
  html=html.slice(0,i)+ms+html.slice(j);
  const ver='v'+new Date().toISOString().replace(/\D/g,'').slice(0,12);
  const bundle=JSON.stringify({v:ver,code:mc,html});
  const gz=pako.gzip(bundle,{level:9}); const b64=Buffer.from(gz).toString('base64');
  const N=Math.ceil(b64.length/32000); fs.mkdirSync(__dirname+'/out',{recursive:true});
  for(let k=0;k<N;k++) fs.writeFileSync(`${__dirname}/out/part${k+1}.txt`, b64.slice(k*32000,(k+1)*32000));
  fs.writeFileSync(__dirname+'/out/manifest.txt', ver+' '+N);
  fs.writeFileSync(__dirname+'/out/bundle.json', bundle);
  fs.writeFileSync(__dirname+'/out/mq-bundle-'+ver+'.gz', Buffer.from(gz));   // 上傳雲端硬碟用這個檔
  console.log('code',mc.length,'html',html.length,'gz',gz.length,'b64',b64.length,'parts',N,ver);
})();
