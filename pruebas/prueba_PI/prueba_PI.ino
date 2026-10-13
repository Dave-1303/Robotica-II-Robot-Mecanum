// Teensy 4.1. Prueba LOCAL de PI, una rueda a la vez, levantada.
// 1..4 seleccionar | v verificar 2s PWM210 | c confirmar direccion | p prueba PI | s parar
// Signos por RUEDA FISICA. Pines de motor por CANAL ELECTRICO.
// Ganancias por rueda (salen de los logs de identificacion_pwm); encoders por grupo de pines.
// Ajustes del 5 oct: enum arriba (el IDE no compilaba), encoders de las ruedas 3 y 4
// intercambiados, y ganancias por rueda (los logs de la identificacion ya eran por rueda fisica).
#include <Arduino.h>
#include <math.h>
#include <stdio.h>
enum Modo {IDLE, VERIFICACION, ENSAYO};
const int EN[4]={2,3,4,5}, IN1[4]={6,8,10,24}, IN2[4]={7,9,11,25};
const int A[4]={28,30,34,36}, B[4]={29,31,35,37};
const int CANAL_MOTOR[4]={0,1,3,2}; // fisica1->canal1,2->2,3->4,4->3
const int GRUPO_ENCODER[4]={0,1,3,2}; // verificar con v; NO se deduce del driver
const int SIGNO_MOTOR[4]={1,-1,1,-1}; // por rueda fisica
const int SIGNO_ENCODER[4]={-1,1,-1,1}; // por rueda fisica
// orden de los logs = rueda fisica 1..4
const float KP_CANAL[4]={1.26680229f,1.17103226f,1.34384833f,0.98344278f};
const float KI_CANAL[4]={18.60252096f,22.27672532f,22.70939295f,18.74861700f};
const float KAW=3.33333333f, DOS_PI=6.28318530718f, CPR=900.0f;
const uint32_t TS_US=50000, LIMITE_DT_US=75000;
volatile long cuentas[4]={0,0,0,0};
void contarA(int i){if(digitalRead(A[i])==digitalRead(B[i]))++cuentas[i];else --cuentas[i];}
void contarB(int i){if(digitalRead(A[i])!=digitalRead(B[i]))++cuentas[i];else --cuentas[i];}
void a1(){contarA(0);} void b1(){contarB(0);} void a2(){contarA(1);} void b2(){contarB(1);}
void a3(){contarA(2);} void b3(){contarB(2);} void a4(){contarA(3);} void b4(){contarB(3);}
void (*ISR_A[4])()={a1,a2,a3,a4};void (*ISR_B[4])()={b1,b2,b3,b4};
Modo modo=IDLE;
int rueda=0,pwm=0; bool verificado[4]={false,false,false,false},confirmado[4]={false,false,false,false};
long anteriores[4]={0,0,0,0},iniciales[4]={0,0,0,0};
uint32_t inicio=0,ultimo=0,ultimaParada=0,filasPerdidas=0,bajaDesde=0;
float integral=0,base=0,suma=0,minW=1e6f,maxW=-1e6f;int muestras=0;bool piIniciado=false;
void snapshot(long c[4]){noInterrupts();for(int i=0;i<4;++i)c[i]=cuentas[i];interrupts();}
void apagar(){for(int i=0;i<4;++i){analogWrite(EN[i],0);digitalWrite(IN1[i],LOW);digitalWrite(IN2[i],LOW);}pwm=0;integral=0;modo=IDLE;ultimaParada=micros();}
void mover(int valor){
 valor=constrain(valor,0,255);int canal=CANAL_MOTOR[rueda];
 // Direccion fija durante esta prueba; nunca invierte con PI.
 if(pwm==0 && valor>0){analogWrite(EN[canal],0);digitalWrite(IN1[canal],SIGNO_MOTOR[rueda]>0?HIGH:LOW);digitalWrite(IN2[canal],SIGNO_MOTOR[rueda]<0?HIGH:LOW);}
 if(valor==0){analogWrite(EN[canal],0);digitalWrite(IN1[canal],LOW);digitalWrite(IN2[canal],LOW);}else analogWrite(EN[canal],valor);
 pwm=valor;
}
void fallo(const char* motivo){apagar();Serial.print("# ABORTADO: ");Serial.println(motivo);}
void ayuda(){Serial.println("# 1..4 seleccionar; v verificar; c confirmar direccion; p prueba PI; s parar.");}
void comenzar(Modo m){
 apagar();snapshot(anteriores);for(int i=0;i<4;++i)iniciales[i]=anteriores[i];
 inicio=ultimo=micros();filasPerdidas=0;bajaDesde=0;integral=0;suma=0;muestras=0;minW=1e6f;maxW=-1e6f;piIniciado=false;modo=m;
 Serial.println("rueda,canal,etapa,t_s,dt_s,ref_rad_s,omega_rad_s,error_rad_s,pwm,saturado,dc1,dc2,dc3,dc4");
 if(m==VERIFICACION){verificado[rueda]=confirmado[rueda]=false;mover(210);}
}
void fila(const char* etapa,float t,float dt,float ref,float omega,int sat,long dc[4]){
 char buf[240];int n=snprintf(buf,sizeof(buf),"%d,%d,%s,%.3f,%.6f,%.4f,%.4f,%.4f,%d,%d,%ld,%ld,%ld,%ld\n",rueda+1,CANAL_MOTOR[rueda]+1,etapa,t,dt,ref,omega,ref-omega,pwm,sat,dc[0],dc[1],dc[2],dc[3]);
 if(n>0 && n<(int)sizeof(buf) && Serial.availableForWrite()>=n)Serial.write((const uint8_t*)buf,n);else ++filasPerdidas;
}
void setup(){
 analogWriteResolution(8); // Misma escala y frecuencia PWM por defecto que prueba anterior.
 for(int i=0;i<4;++i){digitalWrite(EN[i],LOW);pinMode(EN[i],OUTPUT);analogWrite(EN[i],0);digitalWrite(IN1[i],LOW);pinMode(IN1[i],OUTPUT);digitalWrite(IN2[i],LOW);pinMode(IN2[i],OUTPUT);pinMode(A[i],INPUT_PULLUP);pinMode(B[i],INPUT_PULLUP);}
 apagar();for(int i=0;i<4;++i){attachInterrupt(digitalPinToInterrupt(A[i]),ISR_A[i],CHANGE);attachInterrupt(digitalPinToInterrupt(B[i]),ISR_B[i],CHANGE);}Serial.begin(115200);
}
void loop(){
 for(int n=0;n<16 && Serial.available();++n){char c=Serial.read();
  if(c=='s'||c=='S'){apagar();Serial.println("# Parada; integral borrada.");}
  else if(c=='h'){ayuda();}
  else if(c>='1'&&c<='4'){if(modo!=IDLE)Serial.println("# Enviar s antes de cambiar rueda.");else{rueda=c-'1';Serial.print("# Rueda fisica ");Serial.print(rueda+1);Serial.print(" canal ");Serial.println(CANAL_MOTOR[rueda]+1);}}
  else if(c=='c' && modo==IDLE){if(verificado[rueda]){confirmado[rueda]=true;Serial.println("# Direccion fisica confirmada por el usuario.");}else Serial.println("# Primero ejecutar v y corregir cualquier fallo.");}
  else if(c=='v'||c=='p'){
   if(modo!=IDLE)Serial.println("# Ensayo activo: enviar s.");
   else if((uint32_t)(micros()-ultimaParada)<1000000)Serial.println("# Esperar reposo al menos 1 segundo.");
   else if(c=='p' && !confirmado[rueda])Serial.println("# Primero v; observar rueda/direccion; luego c.");
   else comenzar(c=='v'?VERIFICACION:ENSAYO);
  }
 }
 if(modo==IDLE)return;
 if(!Serial){apagar();return;}
 uint32_t ahora=micros(),du=ahora-ultimo;if(du<TS_US)return;
 if(du>LIMITE_DT_US){fallo("periodo mayor a 75 ms");return;}
 long actuales[4],dc[4];snapshot(actuales);float dt=du*1e-6f,t=(ahora-inicio)*1e-6f;ultimo=ahora;
 for(int i=0;i<4;++i){dc[i]=actuales[i]-anteriores[i];anteriores[i]=actuales[i];}
 int enc=GRUPO_ENCODER[rueda];
 float omega=SIGNO_ENCODER[rueda]*DOS_PI*dc[enc]/(CPR*dt);
 if(t>.25f && t<12 && SIGNO_ENCODER[rueda]*(actuales[enc]-iniciales[enc]) < -5){fallo("encoder con signo negativo; revisar signos y grupo");return;}
 if(pwm>=200 && fabsf(omega)<.3f){if(!bajaDesde)bajaDesde=ahora;else if((uint32_t)(ahora-bajaDesde)>750000){fallo("sin velocidad durante 0.75 s: revisar motor/encoder");return;}}else bajaDesde=0;
 if(modo==VERIFICACION){
  fila("VERIFICAR",t,dt,0,omega,0,dc);
  if(t>=2){
   long total=labs(actuales[enc]-iniciales[enc]);bool bien=total>50 && SIGNO_ENCODER[rueda]*(actuales[enc]-iniciales[enc])>0;
   for(int i=0;i<4;++i)if(i!=enc && labs(actuales[i]-iniciales[i])>max(10L,total/10))bien=false;
   apagar();verificado[rueda]=bien;
   Serial.print("# Cambio total encoder1..4: ");for(int i=0;i<4;++i){Serial.print(actuales[i]-iniciales[i]);Serial.print(i==3?'\n':',');}
   Serial.println(bien?"# Encoder compatible. Si SOLO giro la rueda elegida hacia adelante, enviar c.":"# Correspondencia incorrecta: revisar GRUPO_ENCODER y signos; repetir v.");
   Serial.print("# Filas perdidas=");Serial.println(filasPerdidas);
  }return;
 }
 const char* etapa="REPOSO";float ref=0;int sat=0;
 if(t<1)mover(0);
 else if(t<5){etapa="PWM210";mover(210);if(t>=4){suma+=omega;++muestras;minW=fminf(minW,omega);maxW=fmaxf(maxW,omega);}}
 else if(t<12){
  if(!piIniciado){
   if(muestras<15 || suma/muestras<2 || maxW-minW>1.0f){fallo("PWM210 no estable: necesita rango <=1 rad/s en ultimo segundo");return;}
   base=suma/muestras;integral=210.0f-KP_CANAL[rueda]*(base-omega);piIniciado=true;
   Serial.print("# Base medida rad/s=");Serial.println(base,4);
  }
  ref=base+(t>=6 && t<10 ? 2.0f:0.0f);etapa=t<6?"PI_BASE":(t<10?"PI_MAS2":"PI_RETORNO");
  float e=ref-omega,v=KP_CANAL[rueda]*e+integral,u=constrain(v,0.0f,255.0f);sat=(v<0||v>255);
  mover((int)lroundf(u));integral+=dt*(KI_CANAL[rueda]*e+KAW*(u-v));
 }else{etapa="PARADA";mover(0);integral=0;}
 fila(etapa,t,dt,ref,omega,sat,dc);
 if(t>=13){apagar();Serial.print("# Fin. Filas perdidas=");Serial.println(filasPerdidas);}
}
