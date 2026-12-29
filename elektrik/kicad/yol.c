/* Kart yol çizici: 0,1 mm ızgara, 4 kat, sök-yeniden çiz (PathFinder). Girdi/çıktı biçimi yol.py'de.   cc -O3 -o yol yol.c && ./yol girdi cikti tohum tur
 * Her hücre bir yol MERKEZİDİR; genişlik sınıfı c için "başkasının bakırı r_c + pay'dan yakın" bilgisi önceden şişirilmiş ızgaralarda durur. Son söz KiCad kural denetiminindir. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#ifndef VIA_REZ           /* sinyale kapalı (255) alana delik açmanın bedeli; kart -DVIA_REZ= ile değiştirir */
#define VIA_REZ 60
#endif
#ifndef NX                /* ızgara: kart eni ve boyu × 10 + 1; başka kart -DNX= -DNY= ile derler */
#define NX 601
#define NY 991
#endif
#ifndef INCE_R           /* en ince yolun ve deliğin yarıçapı, aralık: ince kurallı kart (modul/kicad PARK) -D ile değiştirir */
#define INCE_R .10f
#define DELIK_R .30f
#define ARALIK .2f
#endif
#define N (NX*NY)
#define L 4
#define NC 5            /* 0: 0,2  1: 0,5  2: 1,0  3: 1,6 mm yol  4: geçiş deliği 0,6 */
static const float YR[NC]={INCE_R,.25f,.50f,.80f,DELIK_R};
static float PAY=ARALIK;
static short *st[NC][L];            /* sabit engel: 0 boş, n yalnız n ağı geçebilir, -1 kimse */
static unsigned char *dy[NC][L];    /* çizilmiş yolların şişirilmiş sayısı */
static float *ge[L];                /* geçmiş çakışma */
static unsigned char *viaYok; static short *rez[L]; static unsigned char *rezK[L]; static short *duz[L];
typedef struct{int net,k;float x0,y0,x1,y1,d;int buyuk;}Pad; static Pad P[4000]; static int np; /* buyuk -2: çizili yolu olan eski pad, yalnız hedef (ek_yol.py) */
static int (*HC)[2]; static int nhc, chc; /* çizili eski yolun hücreleri {ağ, durum}: yeni pad buraya bağlanır */
typedef struct{int s,h;}Net; static Net A[400]; static int nn;
typedef struct{int c;unsigned char l,w;}Hc; /* l: 0-3 yol, 4 delik */
typedef struct{Hc*h;int n,cap;int *kop;int nk;}Yol; static Yol Y[400];
static int nR_[NC][NC]; static short *RX[NC][NC],*RY[NC][NC];
static float *D; static int *on; static unsigned *zmn,*kpl; static unsigned dmg=0; static unsigned *hed; static unsigned hdmg=0;
static unsigned long long rs; static double rnd(){rs^=rs<<13;rs^=rs>>7;rs^=rs<<17;return (rs>>11)/9007199254740992.0;}
static void koyst(int c,int l,int i,int j,int n){if(i<0||j<0||i>=NX||j>=NY)return;short*q=&st[c][l][j*NX+i];if(*q==0)*q=n;else if(*q!=n)*q=-1;}
static void dikd(int c,int l,float x0,float y0,float x1,float y1,float r,int n){ /* dikdörtgene r'den yakın hücreler */
  for(int j=(int)floorf((y0-r)*10);j<=(int)ceilf((y1+r)*10);j++)for(int i=(int)floorf((x0-r)*10);i<=(int)ceilf((x1+r)*10);i++){
    float x=i*.1f,y=j*.1f,dx=fmaxf(fmaxf(x0-x,x-x1),0),dy_=fmaxf(fmaxf(y0-y,y-y1),0); if(dx*dx+dy_*dy_<r*r-1e-5f)koyst(c,l,i,j,n);}}
static void boya(int w,int c0,int ll,int is){ /* w sınıfı bakır parçası, bütün sınıf ızgaralarına */
  int x=c0%NX,y=c0/NX;
  for(int c=0;c<NC;c++){short*rx=RX[w][c],*ry=RY[w][c];int m=nR_[w][c];for(int l=(w==4?0:ll);l<=(w==4?3:ll);l++){unsigned char*g=dy[c][l];for(int k=0;k<m;k++){int i=x+rx[k],j=y+ry[k];if(i>=0&&j>=0&&i<NX&&j<NY)g[j*NX+i]+=is;}}}}
static void boyaNet(int n,int is){Yol*y=&Y[n];for(int k=0;k<y->n;k++){Hc h=y->h[k];boya(h.l==4?4:h.w,h.c,h.l,is);}}
static void ekle(int n,int c,int l,int w){Yol*y=&Y[n];if(y->n==y->cap){y->cap=y->cap?y->cap*2:256;y->h=realloc(y->h,y->cap*sizeof(Hc));}y->h[y->n++]=(Hc){c,l,w};}
static int icinde(Pad*q,int i,int j){ /* yuvarlak köşeli padin içinde mi (yol ucu bakıra kesin değsin) */
  float x=i*.1f,y=j*.1f,w=q->x1-q->x0,h=q->y1-q->y0,m=fminf(w,h)/2,r=q->d>0?m:fminf(m,.25f),e=q->d>0?.12f:.045f;
  float dx=fmaxf(fmaxf(q->x0+r-x,x-q->x1+r),0),dy_=fmaxf(fmaxf(q->y0+r-y,y-q->y1+r),0);return dx*dx+dy_*dy_<=(r-e)*(r-e);}
/* ---- öbek */
typedef struct{float f;int s;}Hp; static Hp*hp;static int nh,ch;
static void it(float f,int s){if(nh==ch){ch=ch?ch*2:1<<16;hp=realloc(hp,ch*sizeof(Hp));}int i=nh++;while(i){int p=(i-1)/2;if(hp[p].f<=f)break;hp[i]=hp[p];i=p;}hp[i]=(Hp){f,s};}
static Hp cek(){Hp r=hp[0],e=hp[--nh];int i=0;for(;;){int k=2*i+1;if(k>=nh)break;if(k+1<nh&&hp[k+1].f<hp[k].f)k++;if(hp[k].f>=e.f)break;hp[i]=hp[k];i=k;}hp[i]=e;return r;}
static unsigned *kvia; /* bu ağın bir deliğine 0,55 mm'den yakın hücreler (delik deliğe binmesin) */
static float pres=1,PC=40,HI=4; static float KATS[4]={1.f,1.f,1.25f,1.f}; static long acik=0;
static inline int gecer(int c,int l,int k,int n){short q=st[c][l][k];return q==0||q==n;}
/* pad p'den hedefe (hdmg damgalı durumlar) en ucuz yol; w: istenen genişlik */
static int ara(int n,int p,int w,int*bx){
  dmg++;nh=0;Pad*q=&P[p];int bul=-1; float vb=16;
  #define HH(i,j) (fmaxf(0,fmaxf(bx[0]-(i),(i)-bx[2]))+fmaxf(0,fmaxf(bx[1]-(j),(j)-bx[3])))*.7f
  for(int l=0;l<L;l++)if(q->k>>l&1){float mx=(q->x0+q->x1)*5,my=(q->y0+q->y1)*5;
    for(int j=(int)ceilf(q->y0*10+.5f);j<=(int)floorf(q->y1*10-.5f);j++)for(int i=(int)ceilf(q->x0*10+.5f);i<=(int)floorf(q->x1*10-.5f);i++){int s=l*N+j*NX+i;if(!icinde(q,i,j)||!gecer(0,l,j*NX+i,n))continue;D[s]=.15f*(fabsf(i-mx)+fabsf(j-my));zmn[s]=dmg;on[s]=-1;it(D[s]+HH(i,j),s);}}
  static const int dx[8]={1,-1,0,0,1,1,-1,-1},dyy[8]={0,0,1,-1,1,-1,1,-1};
  while(nh){Hp h=cek();int s=h.s;if(kpl[s]==dmg)continue;kpl[s]=dmg;acik++;if(hed[s]==hdmg){bul=s;break;}int l=s/N,k=s%N,i=k%NX,j=k/NX;float g=D[s];
    for(int d=0;d<8;d++){int a=i+dx[d],b=j+dyy[d];if(a<0||b<0||a>=NX||b>=NY)continue;int kk=b*NX+a,ss=l*N+kk;if(kpl[ss]==dmg||!gecer(0,l,kk,n))continue;
      float m=KATS[l];short rz=rez[l][kk];if(rz&&rz!=n){if(rezK[l][kk]==255)continue;m*=rezK[l][kk];} if(l==1&&duz[1][kk]!=n)continue;
      m*=1+ge[l][kk]; int mc=w>=2&&gecer(1,l,kk,n)?1:0;if(w>=2&&!mc)m*=6;if(dy[mc][l][kk])m*=1+pres*2; if(w&&(!gecer(w,l,kk,n)||dy[w][l][kk]))m*=1.8f;
      float v=g+m*(d<4?1.f:1.4142f);if(zmn[ss]!=dmg||v<D[ss]-1e-4f){zmn[ss]=dmg;D[ss]=v;on[ss]=s;it(v+HH(a,b),ss);}}
    if(!viaYok[k]&&kvia[k]!=hdmg&&gecer(4,0,k,n)&&gecer(4,1,k,n)&&gecer(4,2,k,n)&&gecer(4,3,k,n)){float m=vb*(1+ge[0][k]+ge[1][k]+ge[2][k]+ge[3][k]);int c=dy[4][0][k]+dy[4][1][k]+dy[4][2][k]+dy[4][3][k];if(c)m*=1+pres*3;
      for(int z=0;z<4;z++)if(rez[z][k]&&rez[z][k]!=n)m+=rezK[z][k]==255&&z!=1?VIA_REZ:6;
      if(w>=2&&A[n].h==3){int es=0;static const int ex[8]={7,-7,0,0,9,-9,0,0},ey[8]={0,0,7,-7,0,0,9,-9};for(int d=0;d<8&&!es;d++){int a=i+ex[d],b=j+ey[d];if(a<9||b<9||a>=NX-9||b>=NY-9)continue;int q=b*NX+a;es=!viaYok[q];for(int z=0;z<4&&es;z++)es=gecer(4,z,q,n)&&!dy[4][z][q];}if(!es)m+=45;} /* eş deliğe yer yok */
      for(int z=0;z<4;z++)if(z!=l){int ss=z*N+k;if(kpl[ss]==dmg||!gecer(0,z,k,n))continue;float v=g+m;if(zmn[ss]!=dmg||v<D[ss]-1e-4f){zmn[ss]=dmg;D[ss]=v;on[ss]=s;it(v+HH(i,j),ss);}}}}
  return bul;}
static int nereden(int p){ /* pad kendi düzleminin içinde ve o katta bakırı var mı */
  Pad*q=&P[p];for(int l=1;l<3;l++)if(q->k>>l&1){int k=(int)lroundf((q->y0+q->y1)*5)*NX+(int)lroundf((q->x0+q->x1)*5);if(duz[l][k]==q->net)return 1;}return 0;}
static void isaretPad(int p,int*bx){Pad*q=&P[p];for(int l=0;l<L;l++)if(q->k>>l&1)for(int j=(int)ceilf(q->y0*10+.5f);j<=(int)floorf(q->y1*10-.5f);j++)for(int i=(int)ceilf(q->x0*10+.5f);i<=(int)floorf(q->x1*10-.5f);i++)if(icinde(q,i,j))hed[l*N+j*NX+i]=hdmg;
  bx[0]=fminf(bx[0],q->x0*10);bx[1]=fminf(bx[1],q->y0*10);bx[2]=fmaxf(bx[2],q->x1*10);bx[3]=fmaxf(bx[3],q->y1*10);}
static int tekk[400]; /* ağın eşsiz kalan güç deliği */
static int cogalt(int n,int bas){ /* bas'tan sonraki güç deliklerinin her birine 0,7–1,5 mm yanına en çok iki eş delik */
  Yol*y=&Y[n];int m=y->n,ek=0;static const int dx[32]={7,-7,0,0,5,5,-5,-5,9,-9,0,0,7,7,-7,-7,12,-12,0,0,9,9,-9,-9,15,-15,0,0,11,11,-11,-11},dyy[32]={0,0,7,-7,5,-5,5,-5,0,0,9,-9,7,-7,7,-7,0,0,12,-12,9,-9,9,-9,0,0,15,-15,11,-11,11,-11};
  for(int k=bas+1;k+1<m;k++)if(y->h[k].l==4){int c=y->h[k].c,a=y->h[k-1].l,b=y->h[k+1].l,s=0;if(a>3||b>3)continue;
    for(int d=0;d<32&&s<2;d++){int i=c%NX+dx[d],j=c/NX+dyy[d];if(i<9||j<9||i>=NX-9||j>=NY-9)continue;int q=j*NX+i,ok=!viaYok[q];for(int l=0;l<4&&ok;l++)ok=gecer(4,l,q,n)&&!dy[4][l][q];
      for(int e=0;e<y->n&&ok;e++)if(y->h[e].l==4){int u=y->h[e].c%NX-i,v=y->h[e].c/NX-j;if(u*u+v*v<42)ok=0;}
      int ax=(dx[d]>0)-(dx[d]<0),ay=(dyy[d]>0)-(dyy[d]<0),L_=abs(dx[d])>abs(dyy[d])?abs(dx[d]):abs(dyy[d]);
      for(int t=0;t<=L_&&ok;t++){int z=(c/NX+ay*t)*NX+c%NX+ax*t;ok=gecer(1,a,z,n)&&!dy[1][a][z]&&gecer(1,b,z,n)&&!dy[1][b][z];}
      if(!ok)continue;for(int t=0;t<=L_;t++)ekle(n,(c/NX+ay*t)*NX+c%NX+ax*t,a,1);ekle(n,q,4,4);for(int t=L_;t>=0;t--)ekle(n,(c/NX+ay*t)*NX+c%NX+ax*t,b,1);
      if(y->nk%64==0)y->kop=realloc(y->kop,(y->nk+64)*sizeof(int));y->kop[y->nk++]=y->n;s++;ek++;}
    if(!s)tekk[n]++;}
  return ek;}
static int cizNet(int n){ /* ağı baştan çizer; bağlanamayan bacak sayısını döndürür */
  Yol*y=&Y[n];y->n=0;y->nk=0;tekk[n]=0;int L_[200],m=0,kalan=0;int esk=0;for(int p=0;p<np;p++)if(P[p].net==n){if(P[p].buyuk==-2)esk=1;else L_[m++]=p;}if(m+esk<2||!m)return 0;
  hdmg++;int bx[4]={1<<20,1<<20,-1,-1};int duzVar=0;if(esk)for(int p=0;p<np;p++)if(P[p].net==n&&P[p].buyuk==-2)isaretPad(p,bx);
  if(esk)for(int k=0;k<nhc;k++)if(HC[k][0]==n){int s=HC[k][1],i=s%N%NX,j=s%N/NX;hed[s]=hdmg;if(i<bx[0])bx[0]=i;if(j<bx[1])bx[1]=j;if(i>bx[2])bx[2]=i;if(j>bx[3])bx[3]=j;}
  for(int l=1;l<3;l++)for(int k=0;k<N;k++)if(duz[l][k]==n){hed[l*N+k]=hdmg;duzVar=1;}
  if(duzVar){bx[0]=0;bx[1]=0;bx[2]=NX;bx[3]=NY;}
  char bag[200]={0};int kal=m;for(int a=0;a<m;a++)if(duzVar&&nereden(L_[a])){bag[a]=1;kal--;isaretPad(L_[a],bx);}
  if(!duzVar&&!esk){int b=0;for(int a=1;a<m;a++)if((P[L_[a]].d>0)>(P[L_[b]].d>0)||((P[L_[a]].d>0)==(P[L_[b]].d>0)&&(P[L_[a]].x1-P[L_[a]].x0)*(P[L_[a]].y1-P[L_[a]].y0)>(P[L_[b]].x1-P[L_[b]].x0)*(P[L_[b]].y1-P[L_[b]].y0)))b=a;bag[b]=1;kal--;isaretPad(L_[b],bx);}
  float ux[200],uy[200];for(int a=0;a<m;a++)ux[a]=(P[L_[a]].x0+P[L_[a]].x1)/2,uy[a]=(P[L_[a]].y0+P[L_[a]].y1)/2;
  while(kal){int en=-1;float ed=1e9;for(int a=0;a<m;a++)if(!bag[a]){float d=1e8;for(int b=0;b<m;b++)if(bag[b]){float t=fabsf(ux[a]-ux[b])+fabsf(uy[a]-uy[b]);if(t<d)d=t;}if(d<ed)ed=d,en=a;}
    int w=P[L_[en]].buyuk?A[n].h:(A[n].s);int s=ara(n,L_[en],w,bx);bag[en]=1;kal--;
    if(s<0){kalan++;if(getenv("AYR"))fprintf(stderr,"  yolsuz ağ %d (%.1f,%.1f)\n",n,ux[en],uy[en]);continue;}
    int bas=y->n,onc=-1;for(int t=s;t>=0;t=on[t]){int l=t/N,k=t%N;if(onc>=0&&onc/N!=l){ekle(n,k,4,4);for(int b=-5;b<=5;b++)for(int a=-5;a<=5;a++)if((a||b)&&a*a+b*b<31){int i=k%NX+a,j=k/NX+b;if(i>=0&&j>=0&&i<NX&&j<NY)kvia[j*NX+i]=hdmg;}}int al=w>=2&&gecer(1,l,k,n)?1:0,ww=ge[l][k]>2*HI?al:w;while(ww>al&&(!gecer(ww,l,k,n)||dy[ww][l][k]))ww--; /* güç yolu, yer varsa en az 0,5 mm */ekle(n,k,l,ww);hed[t]=hdmg;int i=k%NX,j=k/NX;if(i<bx[0])bx[0]=i;if(j<bx[1])bx[1]=j;if(i>bx[2])bx[2]=i;if(j>bx[3])bx[3]=j;onc=t;}
    if(y->nk%64==0)y->kop=realloc(y->kop,(y->nk+64)*sizeof(int));y->kop[y->nk++]=y->n; if(A[n].h==3&&w>=2)cogalt(n,bas); isaretPad(L_[en],bx);}
  return kalan;}
static int cakis(int n,int isaret){ /* n boyanmamışken: kaç hücresi başkasına değiyor */
  Yol*y=&Y[n];int c=0;for(int k=0;k<y->n;k++){Hc h=y->h[k];int b=0;if(h.l==4){for(int l=0;l<4;l++)if(dy[4][l][h.c]){b=1;if(isaret)ge[l][h.c]+=HI;}}else if(dy[h.w][h.l][h.c]){b=1;if(isaret)ge[h.l][h.c]+=HI;}c+=b;}return c;}
int main(int ac,char**av){
  FILE*f=fopen(av[1],"r");rs=88172645463325252ULL+atoi(av[3])*7919ULL;for(int i=0;i<20;i++)rnd();int tur=atoi(av[4]);if(getenv("PC"))PC=atof(getenv("PC"));if(getenv("HI"))HI=atof(getenv("HI"));
  for(int c=0;c<NC;c++)for(int l=0;l<L;l++){st[c][l]=calloc(N,2);dy[c][l]=calloc(N,1);}
  for(int l=0;l<L;l++){ge[l]=calloc(N,4);rez[l]=calloc(N,2);rezK[l]=calloc(N,1);duz[l]=calloc(N,2);}viaYok=calloc(N,1);
  D=malloc(4L*L*N);on=malloc(4L*L*N);zmn=calloc(L*N,4);kpl=calloc(L*N,4);hed=calloc(L*N,4);kvia=calloc(N,4);
  for(int a=0;a<NC;a++)for(int b=0;b<NC;b++){float r=YR[a]+YR[b]+PAY+.003f;int q=(int)ceilf(r*10),m=0;RX[a][b]=malloc(2*(2*q+1)*(2*q+1));RY[a][b]=malloc(2*(2*q+1)*(2*q+1));for(int j=-q;j<=q;j++)for(int i=-q;i<=q;i++)if((i*i+j*j)*.01f<r*r){RX[a][b][m]=i;RY[a][b][m++]=j;}nR_[a][b]=m;}
  char t[16];
  while(fscanf(f,"%15s",t)==1){
    if(!strcmp(t,"AG")){int i,s,h;fscanf(f,"%d %d %d",&i,&s,&h);A[i]=(Net){s,h};if(i>=nn)nn=i+1;}
    else if(!strcmp(t,"PAD")){Pad p;fscanf(f,"%d %d %f %f %f %f %f %d",&p.net,&p.k,&p.x0,&p.y0,&p.x1,&p.y1,&p.d,&p.buyuk);if(p.net>0&&p.buyuk!=-1)P[np++]=p;
      for(int c=0;c<NC;c++)for(int l=0;l<L;l++)if((p.k>>l&1))dikd(c,l,p.x0,p.y0,p.x1,p.y1,YR[c]+PAY+.003f,p.net);
      for(int j=(int)floorf((p.y0-.35f)*10);j<=(int)ceilf((p.y1+.35f)*10);j++)for(int i=(int)floorf((p.x0-.35f)*10);i<=(int)ceilf((p.x1+.35f)*10);i++)if(i>=0&&j>=0&&i<NX&&j<NY){float x=i*.1f,y=j*.1f,ddx=fmaxf(fmaxf(p.x0-x,x-p.x1),0),ddy=fmaxf(fmaxf(p.y0-y,y-p.y1),0);if(ddx*ddx+ddy*ddy<.35f*.35f)viaYok[j*NX+i]=1;}}
    else if(!strcmp(t,"HED")){int n,l,i,j;fscanf(f,"%d %d %d %d",&n,&l,&i,&j);if(nhc==chc){chc=chc?chc*2:4096;HC=realloc(HC,chc*sizeof*HC);}HC[nhc][0]=n;HC[nhc++][1]=l*N+j*NX+i;}
    else if(!strcmp(t,"YASAK")){int k;float x0,y0,x1,y1,r;fscanf(f,"%d %f %f %f %f %f",&k,&x0,&y0,&x1,&y1,&r);for(int c=0;c<NC;c++)for(int l=0;l<L;l++)if(k>>l&1)dikd(c,l,x0,y0,x1,y1,YR[c]+r,-1);}
    else if(!strcmp(t,"KENAR")){float r;fscanf(f,"%f",&r);for(int c=0;c<NC;c++)for(int l=0;l<L;l++)for(int k=0;k<N;k++){float x=(k%NX)*.1f,y=(k/NX)*.1f,q=YR[c]+r;if(x<q||y<q||x>(NX-1)/10.f-q||y>(NY-1)/10.f-q)st[c][l][k]=-1;}}
    else if(!strcmp(t,"REZ")){int n,l,k;float x0,y0,x1,y1;fscanf(f,"%d %d %d %f %f %f %f",&n,&l,&k,&x0,&y0,&x1,&y1);for(int j=(int)(y0*10);j<=y1*10;j++)for(int i=(int)(x0*10);i<=x1*10;i++)if(i<NX&&j<NY){rez[l][j*NX+i]=n;rezK[l][j*NX+i]=k;}}
    else if(!strcmp(t,"DUZ")){int n,l;float x0,y0,x1,y1;fscanf(f,"%d %d %f %f %f %f",&n,&l,&x0,&y0,&x1,&y1);for(int j=(int)ceilf(y0*10);j<=y1*10;j++)for(int i=(int)ceilf(x0*10);i<=x1*10;i++)if(i<NX&&j<NY)duz[l][j*NX+i]=n;}
  }
  fclose(f);
  for(int l=1;l<3;l++)for(int k=0;k<N;k++)if(duz[l][k]&&!gecer(1,l,k,duz[l][k]))duz[l][k]=0; /* düzlemin deliklerle kesilen yeri hedef değil */
  int*sira=malloc(nn*sizeof(int)),m=0;double on_[400];for(int n=1;n<nn;n++){int c=0;float x0=99,y0=99,x1=0,y1=0;for(int p=0;p<np;p++)if(P[p].net==n){c++;x0=fminf(x0,P[p].x0);y0=fminf(y0,P[p].y0);x1=fmaxf(x1,P[p].x1);y1=fmaxf(y1,P[p].y1);}if(c>1){sira[m++]=n;on_[n]=-A[n].h*60+(x1-x0)+(y1-y0)+rnd()*15;}}
  for(int a=0;a<m;a++)for(int b=a+1;b<m;b++)if(on_[sira[b]]<on_[sira[a]]){int x=sira[a];sira[a]=sira[b];sira[b]=x;}
  int *yolsuz=calloc(nn,4),enaz=1<<30,entek=0;Yol*EN=calloc(400,sizeof(Yol));
  for(int T=0;T<tur;T++){int cz=0,cak=0,kal=0,kn=0;pres=.5f*powf(1.12f,T);if(pres>PC)pres=PC;
    for(int a=0;a<m;a++){int n=sira[a];if(T){boyaNet(n,-1);int c=cakis(n,1);if(!c&&!yolsuz[n]&&T>2&&rnd()>.02){boyaNet(n,1);continue;}}yolsuz[n]=cizNet(n);boyaNet(n,1);cz++;}
    for(int a=0;a<m;a++){int n=sira[a];boyaNet(n,-1);int c=cakis(n,0);boyaNet(n,1);cak+=c;kn+=c>0;kal+=yolsuz[n];if(c&&T==tur-1&&getenv("AYR")){Yol*q=&Y[n];boyaNet(n,-1);for(int k=0;k<q->n;k++){Hc h=q->h[k];int b=0;if(h.l==4)for(int l=0;l<4;l++)b|=dy[4][l][h.c];else b=dy[h.w][h.l][h.c];if(b){fprintf(stderr,"  çakışan ağ %d: %d hücre, %.1f,%.1f kat %d\n",n,c,h.c%NX*.1,h.c/NX*.1,h.l);break;}}boyaNet(n,1);}}
    if(T%5==0||!cak||T==tur-1)fprintf(stderr,"t%s tur %d çizilen %d çakışan hücre %d (%d ağ) yolsuz bacak %d açılan %ldM\n",av[3],T,cz,cak,kn,kal,acik/1000000);
    if(cak+kal*50<enaz){enaz=cak+kal*50;entek=0;for(int n=1;n<nn;n++)entek+=tekk[n];for(int n=0;n<nn;n++){EN[n].h=realloc(EN[n].h,(Y[n].n+1)*sizeof(Hc));memcpy(EN[n].h,Y[n].h,Y[n].n*sizeof(Hc));EN[n].n=Y[n].n;EN[n].nk=Y[n].nk;EN[n].kop=realloc(EN[n].kop,(Y[n].nk+1)*sizeof(int));if(Y[n].nk)memcpy(EN[n].kop,Y[n].kop,Y[n].nk*sizeof(int));}}
    if(!cak&&!kal)break;}
  f=fopen(av[2],"w");fprintf(f,"PUAN %d %d\n",enaz,entek);
  for(int n=1;n<nn;n++){int b=0;for(int k=0;k<EN[n].nk;k++){fprintf(f,"Y %d",n);for(int i=b;i<EN[n].kop[k];i++)fprintf(f," %d,%d,%d,%d",EN[n].h[i].c%NX,EN[n].h[i].c/NX,EN[n].h[i].l,EN[n].h[i].w);fprintf(f,"\n");b=EN[n].kop[k];}}
  fclose(f);fprintf(stderr,"t%s SON puan %d tek %d\n",av[3],enaz,entek);return 0;}
