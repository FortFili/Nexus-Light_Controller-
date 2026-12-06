"""Sequenze originali di Filippo Grosso, eseguite senza bloccare la GUI."""
import math
import random
import time

class Classic:
    def __init__(self):
        self.mask=0
    def send(self,ch,on):
        bit=1<<(ch-1)
        self.mask=(self.mask|bit) if on else (self.mask&~bit)
    def tutte_on(self):self.mask|=63
    def tutte_off(self):self.mask&=~63
    def g4e_on(self):self.send(7,True)
    def g4e_off(self):self.send(7,False)
    def g8e_on(self):self.send(8,True)
    def g8e_off(self):self.send(8,False)

    def effetto_lampeggio(self):
        
        while True:
            self.tutte_on(); self.g4e_on(); self.g8e_on(); yield (0.2)
            self.tutte_off(); self.g4e_off(); self.g8e_off(); yield (0.2)

    def effetto_alternato(self):
        
        while True:
            for i in [1,3,5]: self.send(i,1)
            for i in [2,4,6]: self.send(i,0)
            self.g4e_on(); self.g8e_off(); yield (0.28)
            for i in [1,3,5]: self.send(i,0)
            for i in [2,4,6]: self.send(i,1)
            self.g4e_off(); self.g8e_on(); yield (0.28)

    def effetto_random(self):
        
        while True:
            self.tutte_off()
            i=random.randint(1,6); self.send(i,1)
            self.g4e_on() if random.random()>0.5 else self.g4e_off()
            self.g8e_on() if random.random()>0.5 else self.g8e_off()
            yield (random.uniform(0.04,0.20))
            self.send(i,0); yield (0.03)

    def effetto_knightrider(self):
        seq=[1,2,3,4,5,6,5,4,3,2]
        while True:
            for ix,i in enumerate(seq):
    
                self.tutte_off(); self.send(i,1)
                self.g4e_on() if ix<5 else self.g4e_off()
                self.g8e_on() if ix>=5 else self.g8e_off()
                yield (0.09)

    def effetto_progressivo(self):
        
        while True:
            self.g4e_off(); self.g8e_off()
            for i in range(1,7):
    
                self.send(i,1); yield (0.10)
            self.g4e_on(); self.g8e_on(); yield (0.22); self.g4e_off()
            for i in range(6,0,-1):
    
                self.send(i,0); yield (0.07)
            self.g8e_off()

    def effetto_gruppi(self):
        
        while True:
            self.tutte_off()
            for i in random.sample(range(1,7),random.randint(2,4)): self.send(i,1)
            self.g4e_on() if random.random()>0.4 else self.g4e_off()
            self.g8e_on() if random.random()>0.4 else self.g8e_off()
            yield (random.uniform(0.13,0.38))

    def effetto_sinusoide(self):
        fase=0.0
        while True:
            fase=(fase+0.22)%(2*math.pi)
            for c in range(1,4):
                on=math.sin(fase+(c-1)*2.1)>0; self.send(2*c-1,on); self.send(2*c,on)
            self.g4e_on() if math.sin(fase)>0 else self.g4e_off()
            self.g8e_on() if math.sin(fase+1.5)>0 else self.g8e_off()
            yield (0.055)

    def effetto_flash(self):
        
        while True:
            self.tutte_on(); self.g4e_on(); self.g8e_on(); yield (0.05)
            self.tutte_off(); self.g4e_off(); self.g8e_off(); yield (0.16)

    def effetto_vortice(self):
        seq=[1,2,4,6,5,3]; flip=True
        while True:
            for i in seq:
    
                self.tutte_off(); self.send(i,1)
                self.g4e_on() if flip else self.g4e_off()
                self.g8e_on() if not flip else self.g8e_off()
                flip=not flip; yield (0.085)

    def effetto_esplosione(self):
        
        while True:
            for grp in [[3,4],[2,5],[1,6]]:
    
                self.tutte_off()
                for i in grp: self.send(i,1)
                yield (0.09)
            self.g4e_on(); self.g8e_off(); yield (0.10)
            for grp in [[1,6],[2,5],[3,4]]:
    
                self.tutte_off()
                for i in grp: self.send(i,1)
                yield (0.09)
            self.tutte_off(); self.g4e_off(); self.g8e_off(); yield (0.13)

    def effetto_rave(self):
        
        while True:
            self.tutte_off()
            for i in random.sample(range(1,7),random.randint(1,6)): self.send(i,1)
            self.g4e_on() if random.random()>0.5 else self.g4e_off()
            self.g8e_on() if random.random()>0.5 else self.g8e_off()
            yield (random.uniform(0.04,0.12))

    def effetto_binario(self):
        n=0
        while True:
            for bit in range(6): self.send(bit+1,(n>>bit)&1)
            self.g4e_on() if (n%4)<2 else self.g4e_off()
            self.g8e_on() if (n%4)>=2 else self.g8e_off()
            n=(n+1)%64; yield (0.12)

    def effetto_heartbeat(self):
        
        while True:
            self.tutte_on(); self.g4e_on(); self.g8e_on(); yield (0.07)
            self.tutte_off(); self.g4e_off(); self.g8e_off(); yield (0.09)
            self.tutte_on(); self.g4e_on(); self.g8e_off(); yield (0.07)
            self.tutte_off(); self.g4e_off(); self.g8e_off(); yield (0.55)

    def effetto_polizia(self):
        
        while True:
            for i in [1,3,5]: self.send(i,1)
            for i in [2,4,6]: self.send(i,0)
            self.g4e_on(); self.g8e_off(); yield (0.12)
            for i in [1,3,5]: self.send(i,0)
            for i in [2,4,6]: self.send(i,1)
            self.g4e_off(); self.g8e_on(); yield (0.12)

    def effetto_countdown(self):
        
        while True:
            self.tutte_on()
            for i in range(6,0,-1):
    
                yield (0.18); self.send(i,0)
            self.g4e_on(); self.g8e_on(); yield (0.08)
            self.tutte_on(); yield (0.08)
            self.tutte_off(); self.g4e_off(); self.g8e_off(); yield (0.15)

    def effetto_doppio_giro(self):
        step=0
        while True:
            self.tutte_off()
            a=(step%6)+1; b=(5-(step%6))+1
            self.send(a,1)
            if a!=b: self.send(b,1)
            self.g4e_on() if step%2==0 else self.g4e_off()
            self.g8e_on() if step%2==1 else self.g8e_off()
            step+=1; yield (0.10)

    def effetto_rave_party(self):
        PH=3.0
        while True:
            # FASE 1: Buildup
            spd=0.18; dead=time.perf_counter()+PH; seq=[1,2,3,4,5,6]
            while time.perf_counter()<dead:
                for i in seq:
    
                    self.tutte_off(); self.send(i,1)
                    self.g4e_on() if random.random()>0.5 else self.g4e_off()
                    self.g8e_on() if random.random()>0.5 else self.g8e_off()
                    yield (spd)
                spd=max(spd*0.88,0.04); seq=seq[::-1]
    
            # FASE 2: Peak
            dead=time.perf_counter()+PH
            while time.perf_counter()<dead:
                picks=random.sample(range(1,7),random.randint(1,6))
                self.tutte_off()
                for i in picks: self.send(i,1)
                self.g4e_on() if random.random()>0.3 else self.g4e_off()
                self.g8e_on() if random.random()>0.4 else self.g8e_off()
                yield (random.uniform(0.03,0.09))
    
            # FASE 3: Esplosione
            for _ in range(3):
    
                for grp in [[3,4],[2,5],[1,6]]:
    
                    self.tutte_off()
                    for i in grp: self.send(i,1)
                    yield (0.07)
                self.g4e_on(); self.g8e_off(); yield (0.07)
                for grp in [[1,6],[2,5],[3,4]]:
    
                    self.tutte_off()
                    for i in grp: self.send(i,1)
                    yield (0.07)
                self.tutte_off(); self.g4e_off(); self.g8e_on(); yield (0.06)
    
            # FASE 4: Binario
            n=0; dead=time.perf_counter()+PH*0.7
            while time.perf_counter()<dead:
                for bit in range(6): self.send(bit+1,(n>>bit)&1)
                self.g4e_on() if (n%3==0) else self.g4e_off()
                self.g8e_on() if (n%3==1) else self.g8e_off()
                n=(n+1)%64; yield (0.08)
    
            # FASE 5: Heartbeat
            for _ in range(2):
    
                self.tutte_on(); self.g4e_on(); self.g8e_on(); yield (0.06)
                self.tutte_off(); self.g4e_off(); self.g8e_off(); yield (0.08)
                self.tutte_on(); self.g4e_on(); self.g8e_off(); yield (0.06)
                self.tutte_off(); self.g4e_off(); self.g8e_off(); yield (0.55)
    
            # FASE 6: Vortice finale
            spd2=0.14; seq2=[1,2,4,6,5,3,1,2,4,6,5,3]
            for _ in range(3):
                for i in seq2:
    
                    self.tutte_off(); self.send(i,1); yield (spd2)
                self.g4e_on(); self.g8e_off(); yield (0.04)
                self.g4e_off(); self.g8e_on(); yield (0.04); self.g8e_off()
                spd2=max(spd2*0.8,0.03)
            self.tutte_on(); self.g4e_on(); self.g8e_on(); yield (0.15)
            self.tutte_off(); self.g4e_off(); self.g8e_off(); yield (0.4)

    def effetto_metronomo(self):
        """Batte come un metronomo: ogni N secondi tutte ON poi OFF."""
        bpm=120; intervallo=60/bpm
        while True:
            self.tutte_on(); self.g4e_on(); self.g8e_on(); yield (0.08)
            self.tutte_off(); self.g4e_off(); self.g8e_off(); yield (intervallo-0.08)

    def effetto_fiamma_lenta(self):
        """Tre lampade random sempre accese, cambiano lentamente."""
        attive={1,2,3}
        while True:
            for i in range(1,7): self.send(i,1 if i in attive else 0)
            self.g4e_on() if len(attive)>3 else self.g4e_off()
            self.g8e_on() if random.random()>0.6 else self.g8e_off()
            yield (0.4)
            # cambia una lampada random
            esci=random.choice(list(attive))
            entra=random.choice([i for i in range(1,7) if i not in attive])
            attive.discard(esci); attive.add(entra)

    def effetto_tsunami(self):
        """Onda che parte da sinistra, travolge tutto e torna."""
        
        while True:
            for i in range(1,7):
    
                self.send(i,1); yield (0.07)
            self.g4e_on(); self.g8e_on(); yield (0.15)
            for i in range(6,0,-1):
    
                self.send(i,0); yield (0.07)
            self.g4e_off(); self.g8e_off(); yield (0.12)

    def effetto_dna(self):
        """Pattern a doppia elica: 1+6, 2+5, 3+4 in rotazione."""
        pairs=[(1,6),(2,5),(3,4)]; idx=0
        while True:
            self.tutte_off()
            a,b=pairs[idx%3]
            self.send(a,1); self.send(b,1)
            self.g4e_on() if idx%2==0 else self.g4e_off()
            self.g8e_on() if idx%2==1 else self.g8e_off()
            idx+=1; yield (0.11)

    def effetto_morse(self):
        """SOS in morse sulle luci."""
        
        DOT=0.10; DASH=0.30; GAP=0.10; WORD=0.60
        SOS=[(DOT,),(DOT,),(DOT,),(DASH,),(DASH,),(DASH,),(DOT,),(DOT,),(DOT,)]
        while True:
            for (dur,) in SOS:
    
                self.tutte_on(); self.g4e_on(); self.g8e_on(); yield (dur)
                self.tutte_off(); self.g4e_off(); self.g8e_off(); yield (GAP)
            yield (WORD)

    def effetto_discoteca(self):
        """Stroboscopico con pattern sempre diversi."""
        
        patterns=[[1,4],[2,5],[3,6],[1,3,5],[2,4,6],[1,2,3],[4,5,6],[1,6],[2,5],[3,4]]
        idx=0
        while True:
            pat=patterns[idx%len(patterns)]
            self.tutte_off()
            for i in pat: self.send(i,1)
            self.g4e_on() if idx%3==0 else self.g4e_off()
            self.g8e_on() if idx%3==1 else self.g8e_off()
            idx+=1; yield (random.uniform(0.06,0.14))

    def effetto_respiro(self):
        """Effetto respiro: accensione e spegnimento graduale simulato."""
        fase=0.0
        while True:
            fase=(fase+0.08)%(2*math.pi)
            v=math.sin(fase)
            if v>0.7:
                self.tutte_on(); self.g4e_on(); self.g8e_on()
            elif v>0.3:
                for i in [1,2,3,4,5,6]: self.send(i,1 if i%2==0 else 0)
                self.g4e_on(); self.g8e_off()
            elif v>-0.3:
                for i in [1,3,5]: self.send(i,1)
                for i in [2,4,6]: self.send(i,0)
                self.g4e_off(); self.g8e_off()
            else:
                self.tutte_off(); self.g4e_off(); self.g8e_off()
            yield (0.08)

CLASSIC = {'Lampeggio': 'effetto_lampeggio', 'Alternato': 'effetto_alternato', 'Fiamma': 'effetto_random', 'Knight Rider': 'effetto_knightrider', 'Progressivo': 'effetto_progressivo', 'Gruppi': 'effetto_gruppi', 'Sinusoide': 'effetto_sinusoide', 'Strobo': 'effetto_flash', 'Vortice': 'effetto_vortice', 'Esplosione': 'effetto_esplosione', 'Rave Cascade': 'effetto_rave', 'Binario': 'effetto_binario', 'Heartbeat': 'effetto_heartbeat', 'Polizia': 'effetto_polizia', 'Countdown': 'effetto_countdown', 'Doppio Giro': 'effetto_doppio_giro', 'RAVE PARTY': 'effetto_rave_party', 'Metronomo': 'effetto_metronomo', 'Fiamma Lenta': 'effetto_fiamma_lenta', 'Tsunami': 'effetto_tsunami', 'DNA': 'effetto_dna', 'SOS Morse': 'effetto_morse', 'Discoteca': 'effetto_discoteca', 'Respiro': 'effetto_respiro'}
