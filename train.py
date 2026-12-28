"""Train the decoder.

    python train.py --content-dir data/content --style-dir data/style
"""
import argparse
from pathlib import Path

import torch
from PIL import Image
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms
from torchvision.utils import save_image
from tqdm import tqdm

from engine.model import Decoder, Encoder, adain, mean_std


class ImageFolder(Dataset):
    def __init__(self, root, transform):
        self.files = sorted(
            p for p in Path(root).iterdir()
            if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
        )
        self.transform = transform

    def __len__(self):
        return len(self.files)

    def __getitem__(self, index):
        return self.transform(Image.open(self.files[index]).convert("RGB"))


def forever(loader):
    while True:
        yield from loader


def arguments():
    p = argparse.ArgumentParser(description="Train the AdaIN decoder.")
    p.add_argument("--content-dir", required=True)
    p.add_argument("--style-dir", required=True)
    p.add_argument("--vgg", default="weights/vgg_normalised.pth")
    p.add_argument("--out", default="runs/exp1")
    p.add_argument("--resume", help="checkpoint file to continue from")
    p.add_argument("--epochs", type=int, default=200)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--lr", type=float, default=1e-4)
    p.add_argument("--lr-decay", type=float, default=5e-5)
    p.add_argument("--style-weight", type=float, default=10.0)
    p.add_argument("--save-every", type=int, default=20)
    return p.parse_args()


def main():
    args = arguments()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    transform = transforms.Compose(
        [transforms.Resize(512), transforms.RandomCrop(256), transforms.ToTensor()]
    )

    def loader(folder):
        dataset = ImageFolder(folder, transform)
        if len(dataset) < args.batch_size:
            raise SystemExit(f"{folder} needs at least {args.batch_size} images.")
        return DataLoader(dataset, args.batch_size, shuffle=True, drop_last=True)

    content_loader = loader(args.content_dir)
    styles = forever(loader(args.style_dir))

    encoder = Encoder(args.vgg).to(device).eval()
    decoder = Decoder().to(device)
    optimizer = torch.optim.Adam(decoder.parameters(), lr=args.lr)
    start = 0

    if args.resume:
        state = torch.load(args.resume, map_location=device, weights_only=True)
        decoder.load_state_dict(state["decoder"])
        optimizer.load_state_dict(state["optimizer"])
        start = state["epoch"]

    mse = nn.MSELoss()

    for epoch in range(start, args.epochs):
        for group in optimizer.param_groups:
            group["lr"] = args.lr / (1 + args.lr_decay * epoch)

        total = 0.0
        bar = tqdm(content_loader, desc=f"Epoch {epoch + 1}/{args.epochs}")
        for content in bar:
            content = content.to(device)
            style = next(styles).to(device)

            style_features = encoder(style)
            target = adain(encoder(content)[-1], style_features[-1])
            painted = decoder(target)
            painted_features = encoder(painted)

            content_loss = mse(painted_features[-1], target)
            style_loss = 0.0
            for a, b in zip(painted_features, style_features):
                (a_mean, a_std), (b_mean, b_std) = mean_std(a), mean_std(b)
                style_loss = style_loss + mse(a_mean, b_mean) + mse(a_std, b_std)
            loss = content_loss + args.style_weight * style_loss

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            total += loss.item()
            bar.set_postfix(loss=f"{loss.item():.3f}")

        print(f"Average loss: {total / len(content_loader):.4f}")

        if (epoch + 1) % args.save_every == 0 or epoch + 1 == args.epochs:
            torch.save(decoder.state_dict(), out / "decoder_final.pth")
            torch.save(
                {
                    "decoder": decoder.state_dict(),
                    "optimizer": optimizer.state_dict(),
                    "epoch": epoch + 1,
                },
                out / "checkpoint.pt",
            )
            save_image(
                torch.cat([content, style, painted.detach()]).clamp(0, 1),
                out / f"preview_{epoch + 1}.jpg",
                nrow=args.batch_size,
            )


if __name__ == "__main__":
    main()
