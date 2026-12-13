/**
 * Tests for the unchecked ERC20 transfer return value fix (issue #103):
 *  - every ERC20 transfer/transferFrom goes through SafeERC20
 *  - a non-reverting token that returns `false` now reverts the whole tx
 *    instead of silently clearing the task while the payout is lost
 *  - native ETH payouts, refunds and fee withdrawals are unchanged
 */
const { expect } = require("chai");
const { ethers } = require("hardhat");

const PLATFORM_FEE = 500n; // 5% in basis points
const REWARD = 1000n;
const FEE = (REWARD * PLATFORM_FEE) / 10000n;
const PAYOUT = REWARD - FEE;

describe("TaskRouter (#103)", function () {
  let registry, router, token;
  let owner, creator, agentOwner, stranger;
  let agentId;

  async function deadline() {
    const block = await ethers.provider.getBlock("latest");
    return block.timestamp + 3600;
  }

  async function createTokenTask(amount = REWARD) {
    await token.connect(creator).approve(await router.getAddress(), amount);
    await router
      .connect(creator)
      .createTaskWithToken("do work", await deadline(), await token.getAddress(), amount);
    const taskId = (await router.taskCount()) - 1n;
    await router.connect(agentOwner).assignTask(taskId, agentId);
    return taskId;
  }

  async function createEthTask(value = REWARD) {
    await router.connect(creator).createTask("do work", await deadline(), { value });
    const taskId = (await router.taskCount()) - 1n;
    await router.connect(agentOwner).assignTask(taskId, agentId);
    return taskId;
  }

  beforeEach(async function () {
    [owner, creator, agentOwner, stranger] = await ethers.getSigners();

    const Registry = await ethers.getContractFactory("AgentRegistry");
    registry = await Registry.deploy(0);
    await registry.waitForDeployment();

    const Router = await ethers.getContractFactory("TaskRouter");
    router = await Router.deploy(await registry.getAddress(), PLATFORM_FEE);
    await router.waitForDeployment();

    const Token = await ethers.getContractFactory("MockERC20");
    token = await Token.deploy();
    await token.waitForDeployment();
    await token.mint(creator.address, REWARD * 10n);

    await registry.connect(agentOwner).registerAgent("agent", "endpoint");
    agentId = await registry.agentIds(0);
  });

  describe("ERC20 escrow and payout", function () {
    it("escrows the reward with safeTransferFrom", async function () {
      const taskId = await createTokenTask();
      const task = await router.tasks(taskId);

      expect(await token.balanceOf(await router.getAddress())).to.equal(REWARD);
      expect(task.paymentToken).to.equal(await token.getAddress());
      expect(task.reward).to.equal(REWARD);
    });

    it("reverts createTaskWithToken when the token returns false", async function () {
      await token.connect(creator).approve(await router.getAddress(), REWARD);
      await token.setFailTransfers(true);

      await expect(
        router
          .connect(creator)
          .createTaskWithToken("do work", await deadline(), await token.getAddress(), REWARD)
      )
        .to.be.revertedWithCustomError(router, "SafeERC20FailedOperation")
        .withArgs(await token.getAddress());

      expect(await router.taskCount()).to.equal(0n);
    });

    it("pays the agent with safeTransfer, keeping the platform fee", async function () {
      const taskId = await createTokenTask();
      const routerAddress = await router.getAddress();

      await expect(router.connect(agentOwner).completeTask(taskId, "0x"))
        .to.changeTokenBalances(token, [agentOwner, routerAddress], [PAYOUT, -PAYOUT]);

      expect((await router.tasks(taskId)).status).to.equal(2n); // Completed
      expect(await router.feesCollected(await token.getAddress())).to.equal(FEE);
    });

    it("refunds the creator with safeTransfer on cancel", async function () {
      await token.connect(creator).approve(await router.getAddress(), REWARD);
      await router
        .connect(creator)
        .createTaskWithToken("do work", await deadline(), await token.getAddress(), REWARD);
      const taskId = (await router.taskCount()) - 1n;

      const before = await token.balanceOf(creator.address);
      await router.connect(creator).cancelTask(taskId);

      expect(await token.balanceOf(creator.address)).to.equal(before + REWARD);
      expect((await router.tasks(taskId)).status).to.equal(4n); // Cancelled
    });
  });

  describe("non-reverting token returning false", function () {
    it("completeTask reverts the whole tx instead of marking the task complete", async function () {
      const taskId = await createTokenTask();
      const routerAddress = await router.getAddress();

      // The bug: `token.transfer(...)` returns false without reverting, so the
      // unchecked call left the task Completed and the agent unpaid.
      await token.setFailTransfers(true);

      await expect(router.connect(agentOwner).completeTask(taskId, "0x"))
        .to.be.revertedWithCustomError(router, "SafeERC20FailedOperation")
        .withArgs(await token.getAddress());

      const task = await router.tasks(taskId);
      expect(task.status).to.equal(1n); // still Assigned, not Completed
      expect(task.result).to.equal("0x");
      expect(await token.balanceOf(agentOwner.address)).to.equal(0n);
      expect(await token.balanceOf(routerAddress)).to.equal(REWARD);
      expect(await router.feesCollected(await token.getAddress())).to.equal(0n);

      // Once the token behaves again the payout goes through.
      await token.setFailTransfers(false);
      await expect(router.connect(agentOwner).completeTask(taskId, "0x"))
        .to.changeTokenBalance(token, agentOwner, PAYOUT);
    });

    it("cancelTask reverts and keeps the task open when the refund fails", async function () {
      await token.connect(creator).approve(await router.getAddress(), REWARD);
      await router
        .connect(creator)
        .createTaskWithToken("do work", await deadline(), await token.getAddress(), REWARD);
      const taskId = (await router.taskCount()) - 1n;

      await token.setFailTransfers(true);

      await expect(router.connect(creator).cancelTask(taskId))
        .to.be.revertedWithCustomError(router, "SafeERC20FailedOperation")
        .withArgs(await token.getAddress());

      expect((await router.tasks(taskId)).status).to.equal(0n); // still Open
      expect(await token.balanceOf(await router.getAddress())).to.equal(REWARD);

      await token.setFailTransfers(false);
      const before = await token.balanceOf(creator.address);
      await router.connect(creator).cancelTask(taskId);
      expect(await token.balanceOf(creator.address)).to.equal(before + REWARD);
    });

    it("withdrawFees reverts and keeps the accrued fees when the transfer fails", async function () {
      const taskId = await createTokenTask();
      await router.connect(agentOwner).completeTask(taskId, "0x");

      const tokenAddress = await token.getAddress();
      expect(await router.feesCollected(tokenAddress)).to.equal(FEE);

      await token.setFailTransfers(true);

      await expect(router.connect(owner).withdrawFees(tokenAddress))
        .to.be.revertedWithCustomError(router, "SafeERC20FailedOperation")
        .withArgs(tokenAddress);

      expect(await router.feesCollected(tokenAddress)).to.equal(FEE);
      expect(await token.balanceOf(owner.address)).to.equal(0n);
    });
  });

  describe("withdrawFees", function () {
    it("pays accrued ERC20 fees to the registry owner", async function () {
      const taskId = await createTokenTask();
      await router.connect(agentOwner).completeTask(taskId, "0x");

      await expect(router.connect(owner).withdrawFees(await token.getAddress()))
        .to.changeTokenBalance(token, owner, FEE);

      expect(await router.feesCollected(await token.getAddress())).to.equal(0n);
    });

    it("pays accrued ETH fees to the registry owner", async function () {
      const taskId = await createEthTask();
      await router.connect(agentOwner).completeTask(taskId, "0x");

      await expect(router.connect(owner).withdrawFees(ethers.ZeroAddress))
        .to.changeEtherBalance(owner, FEE);

      expect(await router.feesCollected(ethers.ZeroAddress)).to.equal(0n);
    });

    it("rejects callers that are not the registry owner", async function () {
      const taskId = await createTokenTask();
      await router.connect(agentOwner).completeTask(taskId, "0x");

      await expect(
        router.connect(stranger).withdrawFees(await token.getAddress())
      ).to.be.revertedWith("Not admin");
    });

    it("reverts when nothing has been accrued for the token", async function () {
      await expect(
        router.connect(owner).withdrawFees(await token.getAddress())
      ).to.be.revertedWith("No fees");
    });
  });

  describe("native ETH tasks keep working", function () {
    it("completeTask pays the agent in ETH and retains the fee", async function () {
      const taskId = await createEthTask();

      await expect(router.connect(agentOwner).completeTask(taskId, "0x"))
        .to.changeEtherBalance(agentOwner, PAYOUT);

      expect(await ethers.provider.getBalance(await router.getAddress())).to.equal(FEE);
      expect((await router.tasks(taskId)).status).to.equal(2n); // Completed
    });

    it("cancelTask refunds the creator in ETH", async function () {
      await router.connect(creator).createTask("do work", await deadline(), { value: REWARD });
      const taskId = (await router.taskCount()) - 1n;

      await expect(router.connect(creator).cancelTask(taskId))
        .to.changeEtherBalance(creator, REWARD);
    });
  });
});
