import { ReconnectSocket } from "./reconnect";

const wsBase = (import.meta.env.VITE_WS_BASE as string | undefined) ?? "ws://localhost:8000";

export class SignalingClient {
  private socket: ReconnectSocket;
  private pc: RTCPeerConnection | null = null;
  private localStreams: MediaStream[] = [];
  private trackRoles: Record<string, "agent" | "customer"> = {};

  constructor(private readonly callId: string) {
    this.socket = new ReconnectSocket(`${wsBase}/ws/signaling/${callId}`, (event) => this.handleEvent(event), () => {
      void this.makeOffer();
    });
  }

  async start(options?: { agentDeviceId?: string; customerDeviceId?: string }) {
    this.pc = new RTCPeerConnection();
    this.pc.onicecandidate = (event) => {
      if (!event.candidate) return;
      this.socket.send({
        type: "webrtc.ice",
        call_id: this.callId,
        candidate: {
          candidate: event.candidate.candidate,
          sdpMid: event.candidate.sdpMid,
          sdpMLineIndex: event.candidate.sdpMLineIndex,
        },
      });
    };

    try {
      const agentStream = await navigator.mediaDevices.getUserMedia({
        audio: this.constraintsForDevice(options?.agentDeviceId),
      });
      this.localStreams.push(agentStream);
      agentStream.getAudioTracks().forEach((track) => {
        this.trackRoles[track.id] = "agent";
        this.pc?.addTrack(track, agentStream);
      });

      if (options?.customerDeviceId && options.customerDeviceId !== options.agentDeviceId) {
        const customerStream = await navigator.mediaDevices.getUserMedia({
          audio: this.constraintsForDevice(options.customerDeviceId),
        });
        this.localStreams.push(customerStream);
        customerStream.getAudioTracks().forEach((track) => {
          this.trackRoles[track.id] = "customer";
          this.pc?.addTrack(track, customerStream);
        });
      }
    } catch {
      this.pc.addTransceiver("audio", { direction: "sendrecv" });
    }

    this.socket.connect();
  }

  async makeOffer() {
    if (!this.pc) return;
    const offer = await this.pc.createOffer();
    await this.pc.setLocalDescription(offer);
    this.socket.send({ type: "webrtc.offer", call_id: this.callId, sdp: offer.sdp, track_roles: this.trackRoles });
  }

  private async handleEvent(event: any) {
    if (!this.pc) return;
    if (event.type === "webrtc.answer") {
      await this.pc.setRemoteDescription({ type: "answer", sdp: event.sdp });
    }
    if (event.type === "webrtc.ice" && event.candidate) {
      await this.pc.addIceCandidate(event.candidate);
    }
  }

  stop() {
    this.socket.send({ type: "webrtc.end", call_id: this.callId });
    this.localStreams.forEach((stream) => stream.getTracks().forEach((track) => track.stop()));
    this.localStreams = [];
    this.trackRoles = {};
    this.pc?.close();
    this.socket.close();
  }

  private constraintsForDevice(deviceId?: string): MediaTrackConstraints {
    return {
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
      channelCount: 1,
      sampleRate: 16000,
      ...(deviceId ? { deviceId: { exact: deviceId } } : {}),
    };
  }
}
