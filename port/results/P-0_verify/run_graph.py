import sys, time, torch
sys.path.insert(0, "/tmp/claude-1000/s/883963389314/scratchpad/verify")
R = "~/tt-vggt-omega"
sys.path[:0] = [R, R + "/vggt-omega"]
import numfake as nf
from models.demos.vggt_omega.tt import omega_host, omega_constants as K
from models.demos.vggt_omega.tt.ttnn_vggt_omega import TtVggtOmega
order = sys.argv[1]; case = sys.argv[2]
class P(TtVggtOmega):
  if __import__('os').environ.get('NF_BF16') != '1':
      def _bf16(self, t, shape=None):
          t = t.detach().float(); t = t.reshape(shape) if shape is not None else t
          return nf.from_torch(t.contiguous(), dtype=nf.bfloat16, layout=nf.TILE_LAYOUT, device=self.device)
      def _f32(self, t, shape=None): return self._bf16(t, shape)
      def _host_conv_w(self, w): return nf.from_torch(w.detach().float())
      def _host_conv_b(self, b): return None if b is None else nf.from_torch(b.detach().reshape(1,1,1,-1).float())
torch.set_grad_enabled(False)
t0 = time.time()
model = omega_host.load_model()
g = torch.load(f"{R}/golden/{case}/fp32.pt", map_location="cpu", weights_only=False)
images = g["images"]; S = images.shape[1]
port = P(model, nf.FakeDevice(), ttnn_module=nf, order=order)
print("built", round(time.time()-t0,1), flush=True)
def cmp(name, got, ref):
    got = got.float(); ref = ref.float()
    e = (got-ref).abs().max().item(); sc = ref.abs().max().item()
    p = torch.corrcoef(torch.stack([got.double().flatten(), ref.double().flatten()]))[0,1].item()
    print(f"{name:28s} max|d|={e:.3e} max|ref|={sc:.3e} rel={e/sc:.2e} pcc64={p:.10f}", flush=True)
P_ = lambda t, n: __import__("models.demos.vggt_omega.tt.omega_tables", fromlist=["x"]).to_port_order(t, n, order)
F_ = lambda t, n: __import__("models.demos.vggt_omega.tt.omega_tables", fromlist=["x"]).from_port_order(t, n, order)
tok = port.host_embed(images)
cmp("host_embed vs bb_tokens_in", F_(tok, K.BB_N_SPECIAL), g["bb_tokens_in"])
port._prepare(S)
x = nf.from_torch(tok, dtype=nf.float32, layout=nf.TILE_LAYOUT, device=port.device)
x = port._backbone(x); print("bb done", round(time.time()-t0,1), flush=True)
cmp("backbone out norm", F_(nf.to_torch(x), K.BB_N_SPECIAL), g["bb_out_norm"])
tokens = port._assemble(x, S); port._free(x)
cmp("assembled tokens", F_(nf.to_torch(tokens), K.AGG_N_SPECIAL), g["agg_tokens_in"])
inters = port._aggregator(tokens, S); print("agg done", round(time.time()-t0,1), flush=True)
for i, li in zip(range(4), K.CACHE_LAYERS):
    cmp(f"cache_{li:02d}", F_(nf.to_torch(inters[i]), K.AGG_N_SPECIAL), g[f"cache_{li:02d}"])
cam = port._camera_tokens(inters[-1], S)
pose = port._camera_head(cam, S)
raws = port._dense_heads(inters, S); print("heads done", round(time.time()-t0,1), flush=True)
got = port._finish(port._read({"cam_special": cam, "pose_raw": pose, "dense_raw": raws}), images, S)
for k in ("pose_enc", "depth", "depth_conf", "camera_and_register_tokens"):
    cmp(k, got[k], g[k])
