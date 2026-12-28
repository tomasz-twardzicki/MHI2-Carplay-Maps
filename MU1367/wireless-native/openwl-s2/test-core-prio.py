#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Emulator test of the priority code in the cable core (needs unicorn): test-core-prio.py CORE_SO"""
import sys,struct
from unicorn import *; from unicorn.arm_const import *
b=open(sys.argv[1],"rb").read()
R=[UC_ARM_REG_R4,UC_ARM_REG_R5,UC_ARM_REG_R6,UC_ARM_REG_R7]
def run(entry,prio,missing=None,setrc=0,getrc=0):
    u=Uc(UC_ARCH_ARM,UC_MODE_ARM); u.mem_map(0,0x20000); u.mem_write(0,b[:0xb084]); u.mem_map(0x100000,0x10000); u.mem_map(0x200000,0x1000)
    log=[]; F={"pthread_self":0x200000,"pthread_getschedparam":0x200010,"pthread_setschedparam":0x200020}; inv={v:k for k,v in F.items()}
    cs=lambda a:bytes(u.mem_read(a,40)).split(b"\0")[0].decode(); r=lambda x:u.reg_read(x)
    def hook(u,a,n,_):
        ret=None
        if a==0x10d4:
            n=cs(r(UC_ARM_REG_R1)); log.append(("dlsym",r(UC_ARM_REG_R0)-2**32,n)); ret=0 if n==missing else F[n]
        elif a in inv:
            n=inv[a]; p=r(UC_ARM_REG_R2)
            if n=="pthread_self": ret=77
            elif n=="pthread_getschedparam":
                assert r(UC_ARM_REG_R0)==77; u.mem_write(r(UC_ARM_REG_R1),struct.pack("<i",2)); u.mem_write(p,struct.pack("<10i",prio,*range(1,10))); ret=getrc
            else: log.append(("set",r(UC_ARM_REG_R0),r(UC_ARM_REG_R1),struct.unpack("<10i",u.mem_read(p,40)))); ret=setrc
        elif a==0x1548:
            log.append(("log",cs(r(UC_ARM_REG_R0)),r(UC_ARM_REG_R1),r(UC_ARM_REG_R2),struct.unpack("<Q",u.mem_read(r(UC_ARM_REG_SP),8))[0])); ret=0
        if ret is not None:
            for x in (UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_R12): u.reg_write(x,0xdeadbeef)
            u.reg_write(UC_ARM_REG_R0,ret); u.reg_write(UC_ARM_REG_PC,r(UC_ARM_REG_LR))
    u.hook_add(UC_HOOK_CODE,hook)
    for i,x in enumerate(R): u.reg_write(x,100+i)
    u.reg_write(UC_ARM_REG_SP,0x108000); u.reg_write(UC_ARM_REG_LR,0x201000-4 & ~3)
    u.emu_start(entry,0x200ffc,count=500)
    assert u.reg_read(UC_ARM_REG_PC)==0x200ffc and u.reg_read(UC_ARM_REG_SP)==0x108000 and [r(x) for x in R]==[100,101,102,103]
    return [x for x in log if x[0]!="dlsym"], {x[1] for x in log if x[0]=="dlsym"}
rest=tuple(range(1,10))
l,h=run(0x8f50,10); assert l==[("set",77,2,(13,)+rest),("log","alt-rx-prio",10,13,0)],l; print("handle",h)
assert run(0x8f50,10,setrc=1)[0][-1]==("log","alt-rx-prio",10,13,1)
for p in (13,14,20): assert run(0x8f50,p)[0]==[("log","alt-rx-prio",p,13,0)]
for m in ("pthread_self","pthread_getschedparam","pthread_setschedparam"): assert run(0x8f50,10,missing=m)[0]==[]
assert run(0x8f50,10,getrc=3)[0]==[] and run(0x8f4c,10)==([],set())
print("CORE_PRIO_PASS")
