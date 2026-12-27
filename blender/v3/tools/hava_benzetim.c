/* hava_benzetim.c - kabin havasi: D3Q19 kafes Boltzmann (duzenlenmis carpisma + Smagorinsky) ve isi tasinimi (D3Q7).
   hava_benzetim.py derler ve cagirir:  hava_benzetim girdi.bin cikti.bin adim
   girdi : int32 nx ny nz; float32 u_giris nu Cs alfa on_basinc (kafes yogunluk fazlasi); uint8 tur[nx*ny*nz] (0 hava, 1 kati, 2 giris, 3 cikis, 4 on aks bolmesi: basinci on_basinc, iceri giren hava dis sicaklikta); float32 kaynak[nx*ny*nz] (kafes biriminde sicaklik/adim)
   cikti : float32 ort_u[3][N], ort_rho[N], ort_T[N]  (son %60 inin ortalamasi).  Sira: x en hizli. Akis +y yonunde girer. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <dispatch/dispatch.h>
#define PAY 4
#define Q 19
static const int c[Q][3]={{0,0,0},{1,0,0},{-1,0,0},{0,1,0},{0,-1,0},{0,0,1},{0,0,-1},{1,1,0},{-1,-1,0},{1,-1,0},{-1,1,0},{1,0,1},{-1,0,-1},{1,0,-1},{-1,0,1},{0,1,1},{0,-1,-1},{0,1,-1},{0,-1,1}};
static const int ters[Q]={0,2,1,4,3,6,5,8,7,10,9,12,11,14,13,16,15,18,17};
static const float w[Q]={1.f/3,1.f/18,1.f/18,1.f/18,1.f/18,1.f/18,1.f/18,1.f/36,1.f/36,1.f/36,1.f/36,1.f/36,1.f/36,1.f/36,1.f/36,1.f/36,1.f/36,1.f/36,1.f/36};
static float feq(int i,float r,float x,float y,float z){float cu=c[i][0]*x+c[i][1]*y+c[i][2]*z;return w[i]*r*(1+3*cu+4.5f*cu*cu-1.5f*(x*x+y*y+z*z));}
static float geq(int i,float T,float x,float y,float z){return (i?.125f:.25f)*T*(1+4*(c[i][0]*x+c[i][1]*y+c[i][2]*z));}      /* cs2 = 1/4 */
int main(int n,char**v){
  FILE*f=fopen(v[1],"rb");int b[3];float p0[5],*p=p0;if(!f||fread(b,4,3,f)!=3||fread(p,4,5,f)!=5)return 2;
  int nx=b[0],ny=b[1],nz=b[2],N=nx*ny*nz,adim=atoi(v[3]);unsigned char*t=malloc(N);float*S=malloc(4*N);if(fread(t,1,N,f)!=(size_t)N||fread(S,4,N,f)!=(size_t)N)return 2;fclose(f);
  int*L=malloc(4*N),M=0;for(int i=0;i<N;i++)if(t[i]!=1)L[M++]=i;                     /* yalniz hava hucreleri */
  int*no=malloc(4*N);for(int i=0;i<N;i++)no[i]=-1;for(int m=0;m<M;m++)no[L[m]]=m;
  int*K=malloc(4L*Q*M),*ic=malloc(4*M);                                               /* cekme komsusu; -1: duvar */
  for(int m=0;m<M;m++){int a=L[m],x=a%nx,y=a/nx%ny,z=a/nx/ny;ic[m]=-1;
    for(int i=0;i<Q;i++){int X=x-c[i][0],Y=y-c[i][1],Z=z-c[i][2];K[m*Q+i]=(X<0||Y<0||Z<0||X>=nx||Y>=ny||Z>=nz)?-1:no[X+nx*(Y+ny*Z)];
      if(i&&i<7&&K[m*Q+i]>=0&&t[L[K[m*Q+i]]]==0)ic[m]=K[m*Q+i];}}
  float*A=malloc(4L*Q*M),*B=malloc(4L*Q*M),*g=malloc(4L*7*M),*h=malloc(4L*7*M),*U=calloc(5L*M,4);double*O=calloc(5L*M,8);long say=0;
  for(int m=0;m<M;m++){for(int i=0;i<Q;i++)A[m*Q+i]=feq(i,1,0,0,0);for(int i=0;i<7;i++)g[m*7+i]=0;U[m*5+3]=1;}
  float ta=p[3]*4+.5f;
  for(int s=0;s<adim;s++){float ug=p[0]*(s<2000?s/2000.f:1);
    dispatch_apply(PAY,dispatch_get_global_queue(0,0),^(size_t pc){for(int m=(int)((long)M*pc/PAY),m1=(int)((long)M*(pc+1)/PAY);m<m1;m++){float F[Q],G[7];int a=L[m];
      for(int i=0;i<Q;i++){int k=K[m*Q+i];F[i]=k<0?A[m*Q+ters[i]]:A[k*Q+i];}
      for(int i=0;i<7;i++){int k=K[m*Q+i];G[i]=k<0?g[m*7+ters[i]]:g[k*7+i];}
      float r=0,x=0,y=0,z=0,T=0;
      if(t[a]>=2){float*q=ic[m]>=0?U+5*ic[m]:U+5*m;
        if(t[a]==2){r=q[3];x=z=0;y=ug;T=0;}else{r=t[a]==4?1+p[4]:1;x=q[0];y=q[1];z=q[2];T=q[4];if(t[a]==4&&ic[m]>=0){int e=L[ic[m]]-a;if((e==1?x:e==-1?-x:e==nx?y:-y)>0)T=0;}}
        {float k=sqrtf(x*x+y*y+z*z);if(k>.12f){k=.12f/k;x*=k;y*=k;z*=k;}}                  /* acik sinirda hiz siniri: geri akista cozum dagilmasin */
        for(int i=0;i<Q;i++)B[m*Q+i]=feq(i,r,x,y,z);for(int i=0;i<7;i++)h[m*7+i]=geq(i,T,x,y,z);}
      else{for(int i=0;i<Q;i++){r+=F[i];x+=c[i][0]*F[i];y+=c[i][1]*F[i];z+=c[i][2]*F[i];}x/=r;y/=r;z/=r;
        for(int i=0;i<7;i++)T+=G[i];
        float P[6]={0},E[Q];for(int i=0;i<Q;i++){E[i]=feq(i,r,x,y,z);float d=F[i]-E[i];P[0]+=c[i][0]*c[i][0]*d;P[1]+=c[i][1]*c[i][1]*d;P[2]+=c[i][2]*c[i][2]*d;P[3]+=c[i][0]*c[i][1]*d;P[4]+=c[i][0]*c[i][2]*d;P[5]+=c[i][1]*c[i][2]*d;}
        float Pi=sqrtf(P[0]*P[0]+P[1]*P[1]+P[2]*P[2]+2*(P[3]*P[3]+P[4]*P[4]+P[5]*P[5])),t0=3*p[1]+.5f,tau=.5f*(t0+sqrtf(t0*t0+18*1.41421f*p[2]*p[2]*Pi/r)),o=1-1/tau;
        for(int i=0;i<Q;i++){float q=c[i][0]*c[i][0]*P[0]+c[i][1]*c[i][1]*P[1]+c[i][2]*c[i][2]*P[2]+2*(c[i][0]*c[i][1]*P[3]+c[i][0]*c[i][2]*P[4]+c[i][1]*c[i][2]*P[5])-(P[0]+P[1]+P[2])/3;B[m*Q+i]=E[i]+o*4.5f*w[i]*q;}
        float tg=ta+4*(tau-t0)/3/.85f;                                               /* turbulansli Prandtl 0,85 */
        for(int i=0;i<7;i++)h[m*7+i]=G[i]+(geq(i,T,x,y,z)-G[i])/tg+(i?.125f:.25f)*S[a];}
      float*u=U+5*m;u[0]=x;u[1]=y;u[2]=z;u[3]=r;u[4]=T;
      if(s>=adim*2/5)for(int i=0;i<5;i++)O[m*5+i]+=u[i];}});
    if(s>=adim*2/5)say++;float*q=A;A=B;B=q;q=g;g=h;h=q;
    if(s%5000==0){float e=0;for(int m=0;m<M;m++){float*u=U+5*m,q=u[0]*u[0]+u[1]*u[1]+u[2]*u[2];if(q!=q)return 3;if(q>e)e=q;}fprintf(stderr,"%d %.3f\n",s,sqrtf(e));}}
  float*D=calloc(N,4);f=fopen(v[2],"wb");for(int k=0;k<5;k++){memset(D,0,4L*N);for(int m=0;m<M;m++)D[L[m]]=O[m*5+k]/say;fwrite(D,4,N,f);}fclose(f);return 0;}
