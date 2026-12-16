/* Host-only MU1427 regression. SPDX-License-Identifier: GPL-3.0-or-later */
package com.cpmap.rgi;
import de.vw.mib.bap.datatypes.*;
import de.vw.mib.bap.mqbab2.generated.navsd.serializer.*;

public final class TestPhoneLaneReply {
    static int checks;
    static void check(boolean ok) { checks++;if(!ok)throw new AssertionError("MU1427 lane reply "+checks); }
    public static void main(String[] args)throws Exception {
        TestLive.installMocks();
        TestLanes.Feed feed=new TestLanes.Feed();feed.state(1,7,true);
        feed.add(0x5204,TestLanes.instruction(7,TestLanes.lane(0,2,90,0,90)));
        LiveModel.Frame frame=feed.read();TestLive.clock=frame.changed;
        LiveBridge bridge=TestLive.bridge();bridge.incoming=frame;bridge.journalAt=TestLive.clock;bridge.tick(TestLive.clock);
        check(LiveBridge.phoneLanesOwned());
        BAPArrayData source=new BAPArrayData(8);
        ArrayHeader original=new ArrayHeader();original.setRecordAddress(0);
        LaneGuidance_LaneGuidance lane=new LaneGuidance_LaneGuidance(original);
        lane.setPos(3);lane.laneDirection=192;lane.laneSidestreets.setContent("\u0000\u0040");
        lane.laneType=1;lane.laneMarking_left=2;lane.laneMarking_right=1;lane.laneDescription=4;lane.guidanceInfo=2;
        source.add(lane);
        LaneGuidance_StatusArray first=new LaneGuidance_StatusArray();first.setArrayData(source);first.getArrayHeader().setRecordAddress(2);
        PhoneLaneReply.prepare(first);
        LaneGuidance_LaneGuidance a=(LaneGuidance_LaneGuidance)first.getArrayData().get(0);
        check(a!=lane&&a.getArrayHeader()==first.getArrayHeader());
        check(lane.getArrayHeader()==original&&original.getRecordAddress()==0);
        check(a.getPos()==3&&a.laneDirection==192&&a.laneSidestreets.toString().equals(lane.laneSidestreets.toString()));
        check(a.laneType==1&&a.laneMarking_left==2&&a.laneMarking_right==1&&a.laneDescription==4&&a.guidanceInfo==2);
        LaneGuidance_StatusArray hud=new LaneGuidance_StatusArray();hud.setArrayData(source);hud.getArrayHeader().setRecordAddress(1);
        PhoneLaneReply.prepare(hud);
        check(hud.getArrayData()!=first.getArrayData());
        check(((LaneGuidance_LaneGuidance)hud.getArrayData().get(0)).getArrayHeader().getRecordAddress()==1);
        check(a.getArrayHeader().getRecordAddress()==2&&lane.getArrayHeader().getRecordAddress()==0);
        TestLive.route=1; // OEM owns navigation: leave its array and header untouched.
        LaneGuidance_StatusArray oem=new LaneGuidance_StatusArray();oem.setArrayData(source);
        PhoneLaneReply.prepare(oem);check(oem.getArrayData()==source&&lane.getArrayHeader()==original);
        System.out.println("MU1427_LANE_REPLY_PASS checks="+checks+" independent_reply_headers=1 shared_source_intact=1 oem_intact=1");
    }
}
