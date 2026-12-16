/* SPDX-License-Identifier: GPL-3.0-or-later */
package com.cpmap.rgi;
import de.vw.mib.bap.datatypes.BAPArrayData;
import de.vw.mib.bap.mqbab2.generated.navsd.serializer.LaneGuidance_LaneGuidance;
import de.vw.mib.bap.mqbab2.generated.navsd.serializer.LaneGuidance_StatusArray;

/** MU1427 fillRequestData shares the changed-array records, retaining record 0's
 * header. Give phone-owned replies their own records and the requested header.
 * Keep the OEM response, the shared source array and concurrent HUD replies intact.
 */
public final class PhoneLaneReply {
    private PhoneLaneReply() {}
    public static void prepare(LaneGuidance_StatusArray out) {
        if (!LiveBridge.phoneLanesOwned() || out==null) return;
        BAPArrayData source=out.getArrayData();
        if (source.size()>8) return;
        BAPArrayData reply=new BAPArrayData(8);
        for (int i=0;i<source.size();i++) {
            LaneGuidance_LaneGuidance old=(LaneGuidance_LaneGuidance)source.get(i);
            LaneGuidance_LaneGuidance lane=new LaneGuidance_LaneGuidance(out.getArrayHeader());
            lane.setPos(old.getPos());
            lane.laneDirection=old.laneDirection;
            lane.laneSidestreets.setContent(old.laneSidestreets.toString());
            lane.laneType=old.laneType;
            lane.laneMarking_left=old.laneMarking_left;
            lane.laneMarking_right=old.laneMarking_right;
            lane.laneDescription=old.laneDescription;
            lane.guidanceInfo=old.guidanceInfo;
            reply.add(lane);
        }
        out.setArrayData(reply);
    }
}
