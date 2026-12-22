import sys
R=['b','c','d','e','h','l','(hl)','a'];RP=['bc','de','hl','sp'];RP2=['bc','de','hl','af'];CC=['nz','z','nc','c']
AL=['add a,','adc a,','sub ','sbc a,','and ','xor ','or ','cp ']
def op(m,pc):
    o=m[pc];b1=m[pc+1] if pc+1<len(m) else 0;b2=m[pc+2] if pc+2<len(m) else 0
    n='$%02x'%b1;nn='$%04x'%(b1|b2<<8);e=(pc+2+((b1^0x80)-0x80))&0xffff;rel='$%04x'%e
    x=o>>6;y=(o>>3)&7;z=o&7;p=y>>1;q=y&1
    if o==0xcb:
        x2=b1>>6;y2=(b1>>3)&7;z2=b1&7
        if x2==0:return 2,['rlc','rrc','rl','rr','sla','sra','swap','srl'][y2]+' '+R[z2]
        return 2,['','bit','res','set'][x2]+' %d,%s'%(y2,R[z2])
    if x==1:return (1,'halt') if o==0x76 else (1,'ld %s,%s'%(R[y],R[z]))
    if x==2:return 1,AL[y]+R[z]
    T={0x00:(1,'nop'),0x08:(3,'ld (%s),sp'%nn),0x10:(2,'stop'),0x18:(2,'jr '+rel),
       0x02:(1,'ld (bc),a'),0x12:(1,'ld (de),a'),0x22:(1,'ld (hl+),a'),0x32:(1,'ld (hl-),a'),
       0x0a:(1,'ld a,(bc)'),0x1a:(1,'ld a,(de)'),0x2a:(1,'ld a,(hl+)'),0x3a:(1,'ld a,(hl-)'),
       0x07:(1,'rlca'),0x0f:(1,'rrca'),0x17:(1,'rla'),0x1f:(1,'rra'),0x27:(1,'daa'),0x2f:(1,'cpl'),0x37:(1,'scf'),0x3f:(1,'ccf'),
       0xc3:(3,'jp '+nn),0xc9:(1,'ret'),0xd9:(1,'reti'),0xcd:(3,'call '+nn),0xe9:(1,'jp hl'),0xf9:(1,'ld sp,hl'),
       0xe0:(2,'ldh ($ff%02x),a'%b1),0xf0:(2,'ldh a,($ff%02x)'%b1),0xe2:(1,'ld (c),a'),0xf2:(1,'ld a,(c)'),
       0xea:(3,'ld (%s),a'%nn),0xfa:(3,'ld a,(%s)'%nn),0xe8:(2,'add sp,'+n),0xf8:(2,'ld hl,sp+'+n),0xf3:(1,'di'),0xfb:(1,'ei')}
    if o in T:return T[o]
    if x==0:
        if z==0:return 2,'jr %s,%s'%(CC[y-4],rel)
        if z==1:return (3,'ld %s,%s'%(RP[p],nn)) if q==0 else (1,'add hl,'+RP[p])
        if z==3:return 1,('inc ' if q==0 else 'dec ')+RP[p]
        if z==4:return 1,'inc '+R[y]
        if z==5:return 1,'dec '+R[y]
        if z==6:return 2,'ld %s,%s'%(R[y],n)
    if x==3:
        if z==0:return 1,'ret '+CC[y]
        if z==1:return 1,'pop '+RP2[p]
        if z==2 and y<4:return 3,'jp %s,%s'%(CC[y],nn)
        if z==4 and y<4:return 3,'call %s,%s'%(CC[y],nn)
        if z==5 and q==0:return 1,'push '+RP2[p]
        if z==6:return 2,AL[y]+n
        if z==7:return 1,'rst $%02x'%(y*8)
    return 1,'db $%02x'%o
def dis(m,start,end,base=0):
    pc=start
    while pc<end:
        l,s=op(m,pc)
        print('%04x: %-9s %s'%(pc+base,m[pc:pc+l].hex(),s));pc+=l
if __name__=='__main__':
    m=open(sys.argv[1],'rb').read()
    dis(m,int(sys.argv[2],16),int(sys.argv[3],16))
