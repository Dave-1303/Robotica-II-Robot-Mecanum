// Teensy4.1. Modos: 1 cuatro ruedas levantadas; 2 arranque/inversion levantadas;
// 3 movimientos en suelo. Enviar un comando por vez; s parada, h ayuda.
// Ganancias y signos POR RUEDA FISICA. Correcciones del archivo prueba_PI.ino.
#include <Arduino.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
enum Modo {PARADO, SIMULTANEAS, ARRANQUE, SUELO};
struct Paso {const char* nombre;float segundos,vx,vy,giro,omega;};
const int EN[4]={2,3,4,5}, IN1[4]={6,8,10,24}, IN2[4]={7,9,11,25};
const int A[4]={28,30,34,36}, B[4]={29,31,35,37};
const int CANAL_MOTOR[4]={0,1,3,2},GRUPO_ENCODER[4]={0,1,3,2};
const int SIGNO_MOTOR[4]={1,-1,1,-1},SIGNO_ENCODER[4]={-1,1,-1,1};
const float KP[4]={1.26680229f,1.17103226f,1.34384833f,0.98344278f};
const float KI[4]={18.60252096f,22.27672532f,22.70939295f,18.74861700f};
const float KAW=3.33333333f,CPR=900.0f,DOS_PI=6.28318530718f;
const float RADIO=.030f,K_GEOMETRICO=.180f;
const float ACEL_REF=4.0f; // rad/s2: rampa SOLO en pruebas2y3.
const float PWM_MAX_23=230.0f;
// Ensayo: precarga inicial, NO un PWM minimo permanente.
// 130 es un punto de partida conservador; requiere validacion fisica.
const float PRECARGA_PI[4]={130.0f,130.0f,130.0f,130.0f};
const uint32_t TS_US=50000,DT_MAX_US=75000;
// Sentido: avance robot positivo. La inversion siempre pasa por referencia0.
const Paso PASOS2[]={
 {"REPOSO",1,0,0,0,0},{"ADELANTE_3",5,0,0,0,3},
 {"ADELANTE_6",4,0,0,0,6},{"PARADA_1",2,0,0,0,0},
 {"ATRAS_3",5,0,0,0,-3},{"ATRAS_6",4,0,0,0,-6},
 {"PARADA_FINAL",2,0,0,0,0}};
// Confirmar orden cinematica: 1delanteraizq,2delanterader,3traseraizq,4traserader.
// vx positivo adelante, vy izquierda, giro antihorario; m/s y rad/s.
const Paso PASOS3[]={
 {"REPOSO",1,0,0,0,0},
 {"AVANCE",5,.12f,0,0,0},{"PARADA_A",2,0,0,0,0},
 {"RETROCESO",5,-.12f,0,0,0},{"PARADA_B",2,0,0,0,0},
 {"IZQUIERDA",5,0,.12f,0,0},{"PARADA_C",2,0,0,0,0},
 {"DERECHA",5,0,-.12f,0,0},{"PARADA_D",2,0,0,0,0},
 {"GIRO_ANTIHORARIO",5,0,0,.4f,0},{"PARADA_E",2,0,0,0,0},
 {"GIRO_HORARIO",5,0,0,-.4f,0},{"PARADA_FINAL",2,0,0,0,0}};
volatile long cuentas[4]={0,0,0,0};
void contarA(int i){if(digitalRead(A[i])==digitalRead(B[i]))++cuentas[i];else --cuentas[i];}
void contarB(int i){if(digitalRead(A[i])!=digitalRead(B[i]))++cuentas[i];else --cuentas[i];}
void a1(){contarA(0);}void b1(){contarB(0);}void a2(){contarA(1);}void b2(){contarB(1);}
void a3(){contarA(2);}void b3(){contarB(2);}void a4(){contarA(3);}void b4(){contarB(3);}
void (*ISR_A[4])()={a1,a2,a3,a4};void (*ISR_B[4])()={b1,b2,b3,b4};
Modo modo=PARADO;
long anteriores[4]={0,0,0,0};
float w[4]={0,0,0,0},integral[4]={0,0,0,0},ref[4]={0,0,0,0},objetivo[4]={0,0,0,0};
float base[4]={0,0,0,0},sumW[4]={0,0,0,0},minW[4],maxW[4];
int pwm[4]={0,0,0,0},dir[4]={0,0,0,0},quietas[4]={0,0,0,0},sat[4]={0,0,0,0};
uint32_t inicio=0,ultimo=0,ultimaParada=0,filasPerdidas=0,sinPulsosDesde[4]={0,0,0,0},signoDesde[4]={0,0,0,0};
int muestrasBase=0;bool transferido=false;const char* etapa="REPOSO";
void snapshot(long c[4]){noInterrupts();for(int i=0;i<4;++i)c[i]=cuentas[i];interrupts();}
void motor(int i,int valor){
 valor=constrain(valor,-255,255);int canal=CANAL_MOTOR[i],electrico=valor*SIGNO_MOTOR[i];
 if(valor==0){analogWrite(EN[canal],0);digitalWrite(IN1[canal],LOW);digitalWrite(IN2[canal],LOW);}
 else{
  if(pwm[i]==0 || (valor>0)!=(pwm[i]>0)){analogWrite(EN[canal],0);digitalWrite(IN1[canal],electrico>0?HIGH:LOW);digitalWrite(IN2[canal],electrico<0?HIGH:LOW);}
  analogWrite(EN[canal],abs(valor));
 }pwm[i]=valor;
}
void parar(){for(int i=0;i<4;++i){motor(i,0);integral[i]=ref[i]=objetivo[i]=0;dir[i]=quietas[i]=sat[i]=0;sinPulsosDesde[i]=signoDesde[i]=0;}modo=PARADO;ultimaParada=micros();}
void fallo(const char* mensaje,int rueda){parar();Serial.print("# ABORTADO rueda=");Serial.print(rueda+1);Serial.print(" motivo=");Serial.println(mensaje);}
void ayuda(){Serial.println("# 1 simultaneas levantadas; 2 arranque/inversion levantadas; 3 suelo; s parar; h ayuda.");}
void iniciar(int numero){
 parar();modo=(Modo)numero;snapshot(anteriores);inicio=ultimo=micros();filasPerdidas=0;muestrasBase=0;transferido=false;
 for(int i=0;i<4;++i){base[i]=sumW[i]=0;minW[i]=1e6f;maxW[i]=-1e6f;}
 Serial.println("prueba,etapa,rueda,canal,t_s,dt_s,objetivo_rad_s,ref_rad_s,omega_rad_s,error_rad_s,pwm,saturado,espera_sentido");
}
void cinematica(float vx,float vy,float giro){
 objetivo[0]=(vx-vy-K_GEOMETRICO*giro)/RADIO;
 objetivo[1]=(vx+vy+K_GEOMETRICO*giro)/RADIO;
 objetivo[2]=(vx+vy-K_GEOMETRICO*giro)/RADIO;
 objetivo[3]=(vx-vy+K_GEOMETRICO*giro)/RADIO;
}
bool secuencia(float t){
 const Paso* pasos=modo==ARRANQUE?PASOS2:PASOS3;
 int n=modo==ARRANQUE?(int)(sizeof(PASOS2)/sizeof(PASOS2[0])):(int)(sizeof(PASOS3)/sizeof(PASOS3[0]));
 float fin=0;
 for(int j=0;j<n;++j){fin+=pasos[j].segundos;if(t<fin){etapa=pasos[j].nombre;
  if(modo==ARRANQUE)for(int i=0;i<4;++i)objetivo[i]=pasos[j].omega;
  else cinematica(pasos[j].vx,pasos[j].vy,pasos[j].giro);
  return true;}}
 return false;
}
void controlar(int i,float dt,bool rampa){
 sat[i]=0;
 if(fabsf(objetivo[i])<.001f){motor(i,0);integral[i]=ref[i]=0;dir[i]=0;return;}
 int deseado=objetivo[i]>0?1:-1;
 // Antes de iniciar/revertir, exigir 3 muestras casi detenido.
 if(dir[i]!=deseado){motor(i,0);integral[i]=ref[i]=0;
  if(quietas[i]<3)return;
  dir[i]=deseado;
  // Se aplica una sola vez tras confirmar reposo, solo en pruebas 2 y 3.
  // El PI puede reducirla si aparece sobrevelocidad; parar sigue dando PWM0.
  if(modo==ARRANQUE || modo==SUELO)integral[i]=PRECARGA_PI[i];
 }
 if(rampa){float paso=ACEL_REF*dt;ref[i]+=constrain(objetivo[i]-ref[i],-paso,paso);}else ref[i]=objetivo[i];
 // PI de magnitud; salida nunca fuerza inversion para corregir error.
 float e=deseado*(ref[i]-w[i]);float v=KP[i]*e+integral[i];
 float limite=modo==SIMULTANEAS?255.0f:PWM_MAX_23;float u=constrain(v,0.0f,limite);
 sat[i]=(v<0 || v>limite);motor(i,deseado*(int)lroundf(u));
 integral[i]+=dt*(KI[i]*e+KAW*(u-v));
}
void registrar(float t,float dt){
 for(int i=0;i<4;++i){char buf[210];int espera=fabsf(objetivo[i])>.001f && dir[i]!=(objetivo[i]>0?1:-1);
  int n=snprintf(buf,sizeof(buf),"%d,%s,%d,%d,%.3f,%.6f,%.4f,%.4f,%.4f,%.4f,%d,%d,%d\n",(int)modo,etapa,i+1,CANAL_MOTOR[i]+1,t,dt,objetivo[i],ref[i],w[i],ref[i]-w[i],pwm[i],sat[i],espera);
  if(n>0 && n<(int)sizeof(buf) && Serial.availableForWrite()>=n)Serial.write((const uint8_t*)buf,n);else ++filasPerdidas;
 }
}
void setup(){
 analogWriteResolution(8);
 for(int i=0;i<4;++i){digitalWrite(EN[i],LOW);pinMode(EN[i],OUTPUT);analogWrite(EN[i],0);digitalWrite(IN1[i],LOW);pinMode(IN1[i],OUTPUT);digitalWrite(IN2[i],LOW);pinMode(IN2[i],OUTPUT);pinMode(A[i],INPUT_PULLUP);pinMode(B[i],INPUT_PULLUP);}
 parar();for(int i=0;i<4;++i){attachInterrupt(digitalPinToInterrupt(A[i]),ISR_A[i],CHANGE);attachInterrupt(digitalPinToInterrupt(B[i]),ISR_B[i],CHANGE);}Serial.begin(115200);
}
void loop(){
 for(int n=0;n<16 && Serial.available();++n){char c=Serial.read();
  if(c=='s'||c=='S'){parar();Serial.println("# Parada manual.");}
  else if(c=='h')ayuda();
  else if(c>='1' && c<='3'){
   if(modo!=PARADO)Serial.println("# Ensayo activo; enviar s.");
   else if((uint32_t)(micros()-ultimaParada)<1000000)Serial.println("# Esperar reposo al menos1s.");
   else iniciar(c-'0');
  }
 }
 if(modo==PARADO)return;
 if(!Serial){parar();return;}
 uint32_t ahora=micros(),du=ahora-ultimo;if(du<TS_US)return;
 if(du>DT_MAX_US){fallo("periodo mayor75ms",-1);return;}
 long actuales[4];snapshot(actuales);float dt=du*1e-6f,t=(ahora-inicio)*1e-6f;ultimo=ahora;
 for(int i=0;i<4;++i){int enc=GRUPO_ENCODER[i];long dc=actuales[enc]-anteriores[enc];w[i]=SIGNO_ENCODER[i]*DOS_PI*dc/(CPR*dt);
  if(fabsf(w[i])<.5f)quietas[i]=min(quietas[i]+1,3);else quietas[i]=0;
  if(abs(pwm[i])>=180 && labs(dc)<2){if(!sinPulsosDesde[i])sinPulsosDesde[i]=ahora;else if((uint32_t)(ahora-sinPulsosDesde[i])>750000){fallo("PWM alto sin encoder",i);return;}}else sinPulsosDesde[i]=0;
  if(abs(pwm[i])>80 && w[i]*(pwm[i]>0?1:-1)<-.5f){if(!signoDesde[i])signoDesde[i]=ahora;else if((uint32_t)(ahora-signoDesde[i])>200000){fallo("sentido encoder incompatible",i);return;}}else signoDesde[i]=0;
 }
 for(int j=0;j<4;++j)anteriores[j]=actuales[j];
 if(modo==SIMULTANEAS){
  if(t>=19){parar();Serial.print("# Fin prueba1. Filas perdidas=");Serial.println(filasPerdidas);return;}
  if(t<1){etapa="REPOSO";for(int i=0;i<4;++i){objetivo[i]=ref[i]=0;motor(i,0);}}
  else if(t<6){etapa="PWM210";for(int i=0;i<4;++i){objetivo[i]=ref[i]=0;dir[i]=1;motor(i,210);if(t>=5){sumW[i]+=w[i];minW[i]=fminf(minW[i],w[i]);maxW[i]=fmaxf(maxW[i],w[i]);}}if(t>=5)++muestrasBase;}
  else if(t<17){
   if(!transferido){for(int i=0;i<4;++i){if(muestrasBase<15 || sumW[i]/muestrasBase<2 || maxW[i]-minW[i]>1.5f){fallo("base conjunta no estable",i);return;}base[i]=sumW[i]/muestrasBase;integral[i]=210-KP[i]*(base[i]-w[i]);}transferido=true;}
   etapa=t<7?"PI_BASE":(t<11?"PI_COMUN11":(t<15?"PI_COMUN12":"PI_RETORNO"));
   for(int i=0;i<4;++i){objetivo[i]=(t>=7 && t<11)?11.0f:((t>=11 && t<15)?12.0f:base[i]);controlar(i,dt,false);}
  }else{etapa="PARADA";for(int i=0;i<4;++i){objetivo[i]=ref[i]=integral[i]=0;motor(i,0);}}
 }else{
  if(!secuencia(t)){int prueba=(int)modo;parar();Serial.print("# Fin prueba");Serial.print(prueba);Serial.print(". Filas perdidas=");Serial.println(filasPerdidas);return;}
  for(int i=0;i<4;++i)controlar(i,dt,true);
 }
 registrar(t,dt);
}
