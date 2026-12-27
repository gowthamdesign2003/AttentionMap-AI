"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { motion, MotionConfig } from "framer-motion";
import {
  ArrowLeft,
  ArrowUpRight,
  Check,
  Copy,
  FileText,
  Mail,
  Phone,
} from "lucide-react";
import { FaBehance, FaGithub, FaLinkedin, FaMedium } from "react-icons/fa6";
import { Wave } from "../art";
import styles from "./profile.module.css";

const socials = [
  {
    name: "GitHub",
    icon: FaGithub,
    href: "https://github.com/gowthamdesign2003",
  },
  {
    name: "LinkedIn",
    icon: FaLinkedin,
    href: "https://linkedin.com/in/l-gowtham",
  },
  {
    name: "Behance",
    icon: FaBehance,
    href: "https://www.behance.net/gowthaml2",
  },
  { name: "Medium", icon: FaMedium, href: "https://medium.com/@gowthamdob89" },
];
const contacts = [
  {
    label: "Email",
    value: "gowtham.design2003@gmail.com",
    icon: Mail,
    scheme: "mailto:",
  },
  { label: "Phone", value: "+91 8925149793", icon: Phone, scheme: "tel:" },
];
const external = { target: "_blank", rel: "noopener noreferrer" };
const enter = {
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0 },
};

function Contact({
  label,
  value,
  icon: Icon,
  scheme,
}: (typeof contacts)[number]) {
  const [message, setMessage] = useState("");
  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(() => setMessage(""), 3000);
    return () => window.clearTimeout(timer);
  }, [message]);
  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setMessage("Copied");
    } catch {
      setMessage("Select and copy manually");
    }
  }
  return (
    <div className={styles.contact}>
      <span className={styles.symbol}>
        <Icon aria-hidden="true" />
      </span>
      <div>
        <small>
          {label} <span role="status">{message}</span>
        </small>
        <a href={scheme + value.replaceAll(" ", "")}>{value}</a>
      </div>
      <button
        type="button"
        aria-label={`Copy ${label.toLowerCase()}`}
        title={`Copy ${label.toLowerCase()}`}
        onClick={copy}
      >
        {message === "Copied" ? <Check /> : <Copy />}
      </button>
    </div>
  );
}

export default function Profile() {
  return (
    <MotionConfig
      reducedMotion="user"
      transition={{ duration: 0.38, ease: "easeOut" }}
    >
      <main className={styles.page}>
        <nav aria-label="Workspace">
          <Link href="/" className="back">
            <ArrowLeft aria-hidden="true" />
            Back to AttentionMap AI
          </Link>
        </nav>
        <div className={styles.wrap}>
          <motion.section {...enter} className={styles.hero}>
            <div className={styles.wave}>
              <Wave />
            </div>
            <div className={styles.avatar} aria-hidden="true">
              GL
            </div>
            <h1>
              Gowtham <em>L</em>
            </h1>
            <p className={styles.title}>
              AI/ML Engineer <span>|</span> Full-Stack Developer <span>|</span>{" "}
              UI/UX Designer
            </p>
            <p className={styles.bio}>
              I designed and built AttentionMap AI to help teams see where a
              page draws attention and decide what to improve next.
            </p>
            <div className={styles.actions}>
              <a
                className="primary"
                href="https://docs.google.com/document/d/1rgj3MeC3NI7P1uS2_DvyUaqh23pFd1fhkzPmvCJ0hD8/edit?usp=sharing"
                {...external}
              >
                <FileText aria-hidden="true" />
                View Resume
              </a>
              <a
                className="secondary"
                href="https://gowthamsportfolio.framer.ai/"
                {...external}
              >
                Portfolio <ArrowUpRight aria-hidden="true" />
              </a>
            </div>
          </motion.section>
          <motion.div {...enter} className={styles.cards}>
            <section className="panel">
              <h2>Get in touch</h2>
              {contacts.map((item) => (
                <Contact key={item.label} {...item} />
              ))}
            </section>
            <section className="panel">
              <h2>Find me online</h2>
              <div className={styles.grid}>
                {socials.map(({ name, href, icon: Icon }) => (
                  <a key={name} href={href} {...external}>
                    <Icon aria-hidden="true" />
                    {name}
                    <ArrowUpRight aria-hidden="true" />
                  </a>
                ))}
              </div>
            </section>
          </motion.div>
          <footer>
            Designed &amp; Developed by <strong>Gowtham L</strong>
          </footer>
        </div>
      </main>
    </MotionConfig>
  );
}
