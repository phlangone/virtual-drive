"""Integração da sessão independente da GUI e de hardware serial físico."""
import asyncio
from dataclasses import FrozenInstanceError

import pytest

from virtualdrive.controller import Session


def test_local_controls_and_snapshot():
    async def scenario():
        s=Session()
        assert s.snapshot().transport==""
        snap=await s.dispatch("hmi","reference",30)
        assert float(dict((a,v) for a,v,_ in snap.registers)[121])==30
        await s.dispatch("hmi","run",True)
        s.drive.tick(1)
        assert s.snapshot().frequency>0
        await s.dispatch("hmi","run",False)
        s.drive.tick(10)
        assert s.snapshot().stopped
        with pytest.raises(FrozenInstanceError):
            snap.load=0
        await s.dispatch("di",1,True)
        await s.dispatch("ai",5,"V")
        assert s.snapshot().di[0]
        assert s.snapshot().ai[:2]==(5,"V")
        await s.dispatch("load",0.8)
        assert s.snapshot().load==0.8
        await s.dispatch("fault",70)
        assert s.snapshot().fault==70
        await s.dispatch("reset")
        assert s.snapshot().fault==70
        await s.dispatch("clear_injection")
        await s.dispatch("reset")
        assert s.snapshot().fault==0
    asyncio.run(scenario())


def test_preset_and_tcp_lifecycle():
    async def scenario():
        s=Session()
        await s.dispatch("preset","tcp-ready")
        assert s.snapshot().remote
        with pytest.raises(ValueError,match="HMI"):
            await s.dispatch("hmi","run",True)
        await s.dispatch("start","tcp",("127.0.0.1",0,1))
        try:
            assert s.snapshot().transport=="tcp"
            await s.dispatch("pause",True)
            assert s.snapshot().paused
            with pytest.raises(RuntimeError):
                await s.dispatch("preset","factory")
            with pytest.raises(RuntimeError):
                await s.dispatch("start","rtu",("unused",1,1,1))
            await s.dispatch("pause",False)
            assert not s.snapshot().paused
        finally:
            await s.stop()
        assert not s.snapshot().transport
        await s.dispatch("preset","factory")
        assert not s.snapshot().remote
    asyncio.run(scenario())


def test_io_ready_profile():
    async def scenario():
        s=Session()
        snap=await s.dispatch("preset","io-ready")
        assert snap.remote and not snap.transport and snap.stopped
        assert not any(snap.hmi[:5])
        assert snap.di==(False,False,False,False)
        with pytest.raises(ValueError,match="HMI"):
            await s.dispatch("hmi","run",True)
        await s.dispatch("ai",5,"V")
        await s.dispatch("di",2,True)
        await s.dispatch("di",1,True)
        s.drive.tick(10)
        snap=s.snapshot()
        assert snap.frequency==pytest.approx(34.5)
        assert snap.ao[0]==pytest.approx(10*34.5/66)
        assert snap.do==(True,True)
        await s.dispatch("di",2,False)
        s.drive.tick(20)
        assert s.snapshot().frequency==pytest.approx(-34.5)
        await s.dispatch("di",1,False)
        s.drive.tick(10)
        assert s.snapshot().stopped
        await s.dispatch("di",4,True)
        s.drive.tick(10)
        assert abs(s.snapshot().frequency)==pytest.approx(5)
        await s.dispatch("di",4,False)
        s.drive.tick(10)
        assert s.snapshot().stopped
        await s.dispatch("fault",70)
        await s.dispatch("clear_injection")
        await s.dispatch("di",3,True)
        assert s.snapshot().fault==0
    asyncio.run(scenario())
